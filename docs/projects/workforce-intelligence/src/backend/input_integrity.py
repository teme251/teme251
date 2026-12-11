"""Raw-input reproducibility guard for the Hiring Guide."""
from __future__ import annotations

import hashlib
import os

import pandas as pd

from src.backend import config

INPUT_MANIFEST_FILE = "hg_input_manifest.csv"
_CHUNK = 1 << 20


def file_sha256(path: str) -> str:
    """Streamed SHA-256 of a file's bytes."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(_CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def fingerprint_inputs(selected_paths: list[str]) -> pd.DataFrame:
    """One row per selected raw input: file name, SHA-256, size, modified time."""
    rows = []
    for path in selected_paths:
        if not path or not os.path.isfile(path):
            continue
        stat = os.stat(path)
        rows.append({
            "source_file": os.path.basename(path),
            "sha256": file_sha256(path),
            "size_bytes": int(stat.st_size),
            "modified_at": pd.Timestamp(stat.st_mtime, unit="s").isoformat(),
        })
    frame = pd.DataFrame(
        rows, columns=["source_file", "sha256", "size_bytes", "modified_at"]
    )
    return frame.sort_values("source_file").reset_index(drop=True)


def combined_fingerprint(fingerprint: pd.DataFrame) -> str:
    """A single hash-of-hashes for the whole input set."""
    if fingerprint is None or fingerprint.empty:
        return ""
    material = "".join(
        f"{name}:{sha}"
        for name, sha in zip(fingerprint["source_file"], fingerprint["sha256"])
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def verify_hiringguide_inputs_unchanged() -> dict:
    """Refuse to build from processed data when a recorded raw input has changed."""
    manifest_path = os.path.join(config.PROC_HIRINGGUIDE, INPUT_MANIFEST_FILE)
    if not os.path.isfile(manifest_path):
        return {
            "status": "unverifiable",
            "reason": (
                f"{INPUT_MANIFEST_FILE} not found; run "
                "`python -m src.backend.preprocessing.weekly_refresh` to record the raw "
                "input fingerprint."
            ),
            "verified": [],
            "unverifiable": [],
        }

    recorded = pd.read_csv(manifest_path, encoding="utf-8-sig")
    mismatches: list[str] = []
    verified: list[str] = []
    unverifiable: list[str] = []
    for _, row in recorded.iterrows():
        name = str(row["source_file"])
        raw_path = os.path.join(config.RAW_HIRINGGUIDE, name)
        if not os.path.isfile(raw_path):
            unverifiable.append(name)
            continue
        actual = file_sha256(raw_path)
        if actual != str(row["sha256"]):
            mismatches.append(
                f"{name}: processed data was built from {str(row['sha256'])[:12]}… "
                f"but the raw file now hashes to {actual[:12]}…"
            )
        else:
            verified.append(name)

    if mismatches:
        raise RuntimeError(
            "Hiring Guide raw inputs changed after preprocessing — refusing to build from "
            "stale processed data. Re-run "
            "`python -m src.backend.preprocessing.weekly_refresh` to regenerate from the "
            "current input.\n  " + "\n  ".join(mismatches)
        )
    return {
        "status": "verified" if verified else "unverifiable",
        "reason": "" if verified else "recorded inputs not present to re-hash",
        "verified": verified,
        "unverifiable": unverifiable,
    }
