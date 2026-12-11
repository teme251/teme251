"""WorkJam wide -> tall (R4).

WorkJam exports one row per agent with the 6 wheel steps + core as columns.
We melt to tall rows so the data fits Tableau/Workshop and joins cleanly.
"""
from __future__ import annotations

BEHAVIOR_COLUMNS = [
    "wheel_step_1", "wheel_step_2", "wheel_step_3",
    "wheel_step_4", "wheel_step_5", "wheel_step_6", "core",
]


def workjam_wide_to_tall(rows: list[dict]) -> list[dict]:
    """rows: wide dicts with the behavior columns. Returns tall metric rows."""
    tall = []
    for r in rows:
        base = {k: r[k] for k in ("canonical_agent_id", "canonical_location_id",
                                  "performance_period") if k in r}
        for col in BEHAVIOR_COLUMNS:
            if col in r and r[col] not in (None, ""):
                tall.append({**base,
                             "metric_name": col,
                             "metric_value": float(r[col]),
                             "source": "workjam"})
    return tall
