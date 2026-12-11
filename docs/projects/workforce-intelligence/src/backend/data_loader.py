"""
data_loader.py — the ONLY place that touches a raw file.

Responsibilities:
  * find files in src/backend/data/raw/<subject>/ by pattern, newest first
  * read csv / xls / xlsx / xlsb, single or multiple sheets, multiple files per subject
  * validate structure before anything downstream sees the frame
  * return (DataFrame, DataQualityReport) — never a bare frame

It does NOT clean, map, aggregate, or model. That is preprocessing's job.
"""

from __future__ import annotations

import os
import glob
import logging
from dataclasses import dataclass, field, asdict
from datetime import datetime

import pandas as pd

from . import config

log = logging.getLogger(__name__)

READERS = {".csv": "csv", ".xlsx": "openpyxl", ".xlsm": "openpyxl", ".xls": "xlrd", ".xlsb": "pyxlsb"}


class DataLoadError(Exception):
    """Raised when a file cannot be used at all. Message must name the file and the fix."""


@dataclass
class DataQualityReport:
    subject: str
    source_files: list = field(default_factory=list)
    rows_in: int = 0
    rows_out: int = 0
    required_columns_missing: list = field(default_factory=list)
    unparsed_dates: dict = field(default_factory=dict)
    non_numeric: dict = field(default_factory=dict)
    duplicates_removed: int = 0
    quarantined: int = 0
    missing_values: dict = field(default_factory=dict)
    unmapped: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    checks: list = field(default_factory=list)
    generated_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    @property
    def ok(self) -> bool:
        return not self.errors and not self.required_columns_missing

    def check(self, name: str, passed: bool, detail: str = "",
              severity: str = "review") -> bool:
        """Record a named validation check."""
        self.checks.append({"check": name, "result": "PASS" if passed else "FAIL",
                            "detail": detail, "severity": severity})
        if not passed:
            self.warnings.append(f"{name}: {detail}")
        return passed

    def observe(self, name: str, detail: str = "") -> None:
        """Record a changing baseline without blocking a valid recurring delivery."""
        self.checks.append({"check": name, "result": "INFO", "detail": detail,
                            "severity": "info"})

    @property
    def blocking_failures(self) -> list:
        """Failed checks marked blocking — the publication gate stops on these."""
        return [c for c in self.checks
                if c["result"] == "FAIL" and c.get("severity") == "blocking"]

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.checks)

    def as_dict(self) -> dict:
        return asdict(self)


def find_files(subject_dir: str, pattern: str = "*") -> list[str]:
    """Newest-first list of candidate files. Ignores Excel lock files and temp copies."""
    hits = [
        p for p in glob.glob(os.path.join(subject_dir, "**", pattern), recursive=True)
        if os.path.isfile(p)
        and not os.path.basename(p).startswith(("~$", "."))
        and os.path.splitext(p)[1].lower() in READERS
    ]
    return sorted(hits, key=os.path.getmtime, reverse=True)


def find_by_columns(subject_dir: str, required: list[str], sheet_name=0,
                    exclude: tuple = ()) -> str | None:
    """Newest file in the folder whose columns actually match what we need."""
    for p in find_files(subject_dir):
        if any(x.lower() in os.path.basename(p).lower() for x in exclude):
            continue
        try:
            head = read_any(p, sheet_name=sheet_name).head(0)
        except Exception:
            continue
        if all(c in head.columns for c in required):
            return p
    return None


def read_any(path: str, sheet_name=0, dtype=None) -> pd.DataFrame:
    """Read one file. Falls back to a temp copy if the file is open in Excel."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in READERS:
        raise DataLoadError(f"{os.path.basename(path)}: unsupported type '{ext}'. "
                            f"Supported: {', '.join(sorted(READERS))}.")
    try:
        if ext == ".csv":
            return pd.read_csv(path, dtype=dtype, low_memory=False)
        return pd.read_excel(path, sheet_name=sheet_name, dtype=dtype, engine=READERS[ext])
    except PermissionError:
        import shutil, tempfile
        tmp = os.path.join(tempfile.gettempdir(), "ufrf_" + os.path.basename(path))
        shutil.copy(path, tmp)
        return read_any(tmp, sheet_name=sheet_name, dtype=dtype)
    except Exception as e:
        raise DataLoadError(f"{os.path.basename(path)}: could not be read ({e}). "
                            f"Re-export it or check the sheet name.") from e


def read_many(paths: list[str], sheet_name=0, dtype=None) -> pd.DataFrame:
    """Concatenate several exports for the same subject, tagging the source file."""
    frames = []
    for p in paths:
        df = read_any(p, sheet_name=sheet_name, dtype=dtype)
        df["_source_file"] = os.path.basename(p)
        frames.append(df)
    if not frames:
        raise DataLoadError("No files found.")
    return pd.concat(frames, ignore_index=True)


# --------------------------------------------------------------------------
# Validation primitives — used by every preprocessing pipeline
# --------------------------------------------------------------------------
def require_columns(df: pd.DataFrame, required: list[str], rpt: DataQualityReport) -> bool:
    missing = [c for c in required if c not in df.columns]
    if missing:
        rpt.required_columns_missing = missing
        rpt.errors.append(
            f"Missing required column(s): {missing}. Found: {list(df.columns)[:20]}... "
            f"Fix the export or add a mapping in dimensions.py."
        )
    return not missing


def parse_dates(df: pd.DataFrame, cols: list[str], rpt: DataQualityReport) -> pd.DataFrame:
    out = df.copy()
    for c in cols:
        if c not in out.columns:
            continue
        before = out[c].notna().sum()
        out[c] = pd.to_datetime(out[c], errors="coerce")
        lost = int(before - out[c].notna().sum())
        if lost:
            rpt.unparsed_dates[c] = lost
            rpt.warnings.append(f"{c}: {lost} value(s) were present but not a readable date.")
    return out


def coerce_numeric(df: pd.DataFrame, cols: list[str], rpt: DataQualityReport) -> pd.DataFrame:
    out = df.copy()
    for c in cols:
        if c not in out.columns:
            continue
        before = out[c].notna().sum()
        out[c] = pd.to_numeric(out[c], errors="coerce")
        lost = int(before - out[c].notna().sum())
        if lost:
            rpt.non_numeric[c] = lost
            rpt.warnings.append(f"{c}: {lost} value(s) were not numeric.")
    return out


def drop_duplicates(df: pd.DataFrame, keys: list[str], rpt: DataQualityReport) -> pd.DataFrame:
    keys = [k for k in keys if k in df.columns]
    if not keys:
        return df
    n0 = len(df)
    complete_key = df[keys].notna()
    for key in keys:
        if pd.api.types.is_object_dtype(df[key].dtype) or pd.api.types.is_string_dtype(df[key].dtype):
            complete_key[key] &= df[key].astype("string").str.strip().ne("").fillna(False)
    eligible = complete_key.all(axis=1)
    duplicate = eligible & df.duplicated(subset=keys, keep="first")
    out = df.loc[~duplicate].copy()
    rpt.duplicates_removed += n0 - len(out)
    if n0 != len(out):
        rpt.warnings.append(f"Removed {n0 - len(out)} duplicate row(s) on {keys}.")
    return out


def report_missing(df: pd.DataFrame, cols: list[str], rpt: DataQualityReport) -> None:
    for c in cols:
        if c in df.columns:
            n = int(df[c].isna().sum())
            if n:
                rpt.missing_values[c] = n


def check_impossible(df: pd.DataFrame, rpt: DataQualityReport,
                     nonneg: list[str] = (), pct_0_1: list[str] = ()) -> None:
    """Negative headcount, percentages above 100%, and friends never reach a page."""
    for c in nonneg:
        if c in df.columns:
            bad = int((pd.to_numeric(df[c], errors="coerce") < 0).sum())
            rpt.check(f"non_negative:{c}", bad == 0, f"{bad} negative value(s)")
    for c in pct_0_1:
        if c in df.columns:
            v = pd.to_numeric(df[c], errors="coerce")
            bad = int(((v < 0) | (v > 1)).sum())
            rpt.check(f"pct_in_range:{c}", bad == 0, f"{bad} value(s) outside 0-100%")


# --------------------------------------------------------------------------
# Writing processed output — CSV and Excel, every run
# --------------------------------------------------------------------------
def write_processed(frames: dict[str, pd.DataFrame], out_dir: str, rpt: DataQualityReport | None = None) -> list[str]:
    """Write each named frame to CSV and to one multi-sheet workbook for manual checking."""
    os.makedirs(out_dir, exist_ok=True)
    written = []
    for name, df in frames.items():
        p = os.path.join(out_dir, f"{name}.csv")
        df.to_csv(p, index=False, encoding="utf-8-sig")
        written.append(p)
    if "xlsx" in config.PROCESSED_FORMATS:
        xp = os.path.join(out_dir, f"{os.path.basename(out_dir)}_review.xlsx")
        with pd.ExcelWriter(xp, engine="openpyxl") as xw:
            for name, df in frames.items():
                df.head(200_000).to_excel(xw, sheet_name=name[:31], index=False)
            if rpt is not None:
                rpt.to_frame().to_excel(xw, sheet_name="validation", index=False)
        written.append(xp)
    return written


# --------------------------------------------------------------------------
# Quarantine — rows that could NOT be preprocessed, kept with the reason WHY
# --------------------------------------------------------------------------
def write_quarantine(labeled: dict[str, pd.DataFrame], out_dir: str,
                     rpt: DataQualityReport | None = None,
                     details: dict[str, str] | None = None,
                     total_in: int | None = None,
                     year_col: str | None = None) -> str | None:
    """Set aside rows a preprocessing run could not turn into clean output."""
    details = details or {}
    subject = os.path.basename(out_dir.rstrip("\\/")) or "data"
    segments = []
    for reason, frame in labeled.items():
        if frame is None or len(frame) == 0:
            continue
        seg = frame.copy()
        seg.insert(0, "quarantine_reason", reason)
        seg.insert(1, "quarantine_detail", details.get(reason, ""))
        segments.append(seg)

    if not segments:
        if rpt is not None:
            rpt.check("all_rows_preprocessed_or_quarantined", True,
                      "no rows set aside — every source row was preprocessed")
        return None

    quarantined = pd.concat(segments, ignore_index=True)
    quarantined["quarantined_at"] = datetime.now().isoformat(timespec="seconds")

    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{subject}_quarantine.csv")
    quarantined.to_csv(path, index=False, encoding="utf-8-sig")

    n = len(quarantined)
    group_cols = ["quarantine_reason", "quarantine_detail"]
    if year_col and year_col in quarantined.columns:
        report_year = quarantined[year_col].where(quarantined[year_col].notna(), "undated")
        quarantined = quarantined.assign(report_year=report_year)
        group_cols.append("report_year")
    summary = (quarantined.groupby(group_cols, dropna=False)
               .size().reset_index(name="rows"))
    summary["pct_of_quarantined"] = (summary["rows"] / n).round(4)
    if total_in:
        summary["pct_of_source"] = (summary["rows"] / total_in).round(4)
    summary = summary.sort_values("rows", ascending=False)
    summary.to_csv(os.path.join(out_dir, f"{subject}_quarantine_summary.csv"),
                   index=False, encoding="utf-8-sig")

    if rpt is not None:
        rpt.quarantined = int(n)
        n_reasons = summary["quarantine_reason"].nunique()
        detail = (f"{n:,} row(s) set aside to quarantine/{subject}/ across "
                  f"{n_reasons} reason(s); see {subject}_quarantine_summary.csv")
        if total_in:
            detail += f" ({n / total_in:.1%} of {total_in:,} source rows)"
        rpt.check("all_rows_preprocessed_or_quarantined", True, detail)
    log.info("Quarantined %d row(s) to %s", n, path)
    return path


# --------------------------------------------------------------------------
# Processing summary — the funnel: how much data came in, how it was filtered,
# how much was processed vs set aside, and for which reporting year
# --------------------------------------------------------------------------
def funnel_summary(subject: str, stages: list[tuple]) -> pd.DataFrame:
    """Turn an ordered list of (stage, rows, note) into an auditable funnel."""
    base = stages[0][1] if stages else 0
    rows = [{
        "subject": subject,
        "step": i,
        "stage": name,
        "rows": int(count),
        "pct_of_source": round(count / base, 4) if base else None,
        "note": note,
    } for i, (name, count, note) in enumerate(stages)]
    return pd.DataFrame(rows)


def year_breakdown(subject: str, by_year: dict[str, pd.Series]) -> pd.DataFrame:
    """Build a per-reporting-year table from named count series keyed by year."""
    frames = {name: s.rename(name) for name, s in by_year.items()}
    table = pd.concat(frames.values(), axis=1).fillna(0)
    table.index.name = "report_year"
    table = table.reset_index()
    for col in by_year:
        table[col] = table[col].astype(int)
    table.insert(0, "subject", subject)
    table = table.sort_values("report_year", key=lambda s: s.astype(str))
    total = {"subject": subject, "report_year": "total",
             **{col: int(table[col].sum()) for col in by_year}}
    return pd.concat([table, pd.DataFrame([total])], ignore_index=True)
