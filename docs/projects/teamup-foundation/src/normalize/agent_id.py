"""Agent ID normalization (R2).

Operational ID is 5 digits. Canonical form:
  US     -> 6-digit zero-padded   12345 -> 012345
  Canada -> "C" + 5-digit         12345 -> C12345

Country must be supplied by the caller (for Medallia it comes from which report
the row was pulled from, since Medallia cannot emit the "C" prefix).
"""
from __future__ import annotations

_CA = {"CA", "CAN", "CANADA"}


def _core_five(raw_id) -> str:
    """Strip any leading C, keep digits, return the last 5 (zero-padded)."""
    s = str(raw_id).strip().upper()
    if s.startswith("C"):
        s = s[1:]
    digits = "".join(ch for ch in s if ch.isdigit())
    if not digits:
        raise ValueError(f"no digits in agent id: {raw_id!r}")
    return digits.zfill(5)[-5:]


def normalize_agent_id(raw_id, country: str) -> str:
    five = _core_five(raw_id)
    if str(country).strip().upper() in _CA:
        return f"C{five}"
    return f"0{five}"  # US -> 6-digit zero-pad


def country_from_report(report_name: str) -> str:
    """Derive country from a Medallia report filename/label (R2)."""
    name = str(report_name).lower()
    if "canada" in name or "_ca" in name or "-ca" in name:
        return "CA"
    return "US"
