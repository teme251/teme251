"""Shared row-filtering rules used by every forecasting subject."""
from __future__ import annotations

from collections.abc import Mapping, Sequence

import pandas as pd

from . import config


def normalize_brand_codes(values: pd.Series) -> pd.Series:
    """Normalize numeric codes and historical brand names to flat codes."""
    text = values.astype("string").str.strip().str.replace(r"\\.0$", "", regex=True)
    return text.str.casefold().map(config.BRAND_ALIASES).fillna("UNMAPPED")


def normalize_brand_selection(values: Sequence[str]) -> tuple[str, ...] | None:
    """Return a canonical subset, or None when selection means all/no filtering."""
    requested = {str(value).strip() for value in values}
    selected = tuple(code for code in config.BRAND_CODES if code in requested)
    return None if not selected or selected == config.BRAND_CODES else selected


def apply_filters(data: pd.DataFrame, filters: Mapping | None,
                  column_aliases: Mapping[str, str] | None = None) -> pd.DataFrame:
    """Apply shared filters; brand is always a flat WHERE code IN (...) predicate."""
    out = data
    aliases = dict(column_aliases or {})
    for key, value in (filters or {}).items():
        column = aliases.get(key, key)
        if value is None or column not in out.columns:
            continue
        if key == "brand":
            selected = (value,) if isinstance(value, str) else tuple(value)
            out = out[normalize_brand_codes(out[column]).isin(selected)]
        elif isinstance(value, (list, tuple, set, frozenset)):
            out = out[out[column].isin(value)]
        else:
            out = out[out[column].eq(value)]
    return out
