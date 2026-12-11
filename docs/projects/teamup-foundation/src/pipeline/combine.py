"""Combine CSI + Medallia + WorkJam into one tall dataset (R1, R5).

Runnable locally on sample_data:
    python -m src.pipeline.combine
"""
from __future__ import annotations
import csv
from pathlib import Path

from src.normalize.agent_id import normalize_agent_id, country_from_report
from src.normalize.location import load_mnemonic_map, resolve_location
from src.normalize.reshape import workjam_wide_to_tall

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "sample_data"
MAP = ROOT / "reference" / "location_mnemonic_map.csv"


def _read(name):
    with open(DATA / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _attach_keys(row, country, mapping):
    cid, lname, brand, flag = resolve_location(row["mnemonic"], mapping)
    return {
        "canonical_agent_id": normalize_agent_id(row["agent_id"], country),
        "canonical_location_id": cid,
        "location_name": lname,
        "brand": brand,
        "performance_period": row["performance_period"],
        "quality_flag": flag,
    }


def build_combined():
    mapping = load_mnemonic_map(MAP)
    tall = []

    # CSI (revenue spine)
    for r in _read("csi_sales.csv"):
        keys = _attach_keys(r, r.get("country", "US"), mapping)
        tall.append({**keys, "metric_name": "sales_eligible",
                     "metric_value": float(r["sales_eligible"]), "source": "csi"})

    # Medallia — country derived from report label (R2)
    for r in _read("medallia.csv"):
        country = country_from_report(r["report"])
        keys = _attach_keys(r, country, mapping)
        for m in ("nps", "helpfulness"):
            tall.append({**keys, "metric_name": m,
                         "metric_value": float(r[m]), "source": "medallia"})

    # WorkJam — normalize keys then reshape wide->tall (R4)
    wj_wide = []
    for r in _read("workjam.csv"):
        keys = _attach_keys(r, r.get("country", "US"), mapping)
        wj_wide.append({**r, **{k: keys[k] for k in
                        ("canonical_agent_id", "canonical_location_id", "performance_period")}})
    tall.extend(workjam_wide_to_tall(wj_wide))
    return tall


if __name__ == "__main__":
    rows = build_combined()
    cols = ["canonical_agent_id", "canonical_location_id", "brand",
            "performance_period", "metric_name", "metric_value", "source", "quality_flag"]
    print(" | ".join(cols))
    for row in rows:
        print(" | ".join(str(row.get(c, "")) for c in cols))
    flags = [r for r in rows if r.get("quality_flag")]
    print(f"\n{len(rows)} rows, {len(flags)} flagged for review.")
