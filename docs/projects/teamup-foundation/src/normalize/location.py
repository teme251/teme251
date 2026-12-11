"""Location resolution (R3).

Resolve a brand/mnemonic to a single canonical location id via a mapping table.
Never join on location name. Unmapped mnemonics are flagged, not dropped.
"""
from __future__ import annotations
import csv
from pathlib import Path


def load_mnemonic_map(path: str | Path) -> dict:
    """mnemonic(upper) -> {canonical_location_id, location_name, brand}"""
    out = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = row["mnemonic"].strip().upper()
            out[key] = {
                "canonical_location_id": row["canonical_location_id"].strip(),
                "location_name": row["location_name"].strip(),
                "brand": row["brand"].strip(),
            }
    return out


def resolve_location(mnemonic: str, mapping: dict):
    """Returns (canonical_location_id, location_name, brand, quality_flag)."""
    row = mapping.get(str(mnemonic).strip().upper())
    if row is None:
        return (None, None, None, "unmapped_location")
    return (row["canonical_location_id"], row["location_name"], row["brand"], None)
