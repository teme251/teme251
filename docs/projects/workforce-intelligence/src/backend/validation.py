"""
validation.py — shared measurement. Backtesting, error, confidence, prediction intervals.

Turnover, fallout and the hiring guide each have their OWN model, but they must be
scored the same way or "confidence" means three different things on three pages.
So the scoring lives here once, and each model imports it.

Nothing in this file invents a number. Confidence is derived from measured backtest
error, sample size, horizon and completeness — if any of those is missing, the answer
is config.CONFIDENCE_UNKNOWN_LABEL and a sentence saying which one was missing.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config


# --------------------------------------------------------------------------
# Error measures
# --------------------------------------------------------------------------
def mae(a, f):   return float(np.mean(np.abs(np.asarray(a, float) - np.asarray(f, float))))
def rmse(a, f):  return float(np.sqrt(np.mean((np.asarray(a, float) - np.asarray(f, float)) ** 2)))
def bias(a, f):  return float(np.mean(np.asarray(f, float) - np.asarray(a, float)))


def wape(actual, forecast) -> float:
    """Weighted absolute percentage error: sum|a-f| / sum|a|.

    This is the primary measure. MAPE is unusable here: a site-month with zero
    terminations is common and MAPE divides by it. WAPE degrades gracefully, stays
    interpretable as a percentage, and can be aggregated across sites.
    """
    a = np.asarray(actual, float); f = np.asarray(forecast, float)
    denom = np.sum(np.abs(a))
    return float(np.sum(np.abs(a - f)) / denom) if denom > 0 else np.nan


def mape_when_nonzero(actual, forecast) -> float:
    a = np.asarray(actual, float); f = np.asarray(forecast, float)
    m = a != 0
    return float(np.mean(np.abs((a[m] - f[m]) / a[m]))) if m.any() else np.nan


def score(actual, forecast) -> dict:
    a, f = np.asarray(actual, float), np.asarray(forecast, float)
    ok = ~(np.isnan(a) | np.isnan(f))
    if ok.sum() == 0:
        return {m: np.nan for m in config.ERROR_MEASURES} | {"n": 0}
    a, f = a[ok], f[ok]
    return {"n": int(ok.sum()), "mae": mae(a, f), "rmse": rmse(a, f), "wape": wape(a, f),
            "bias": bias(a, f), "mape_when_nonzero": mape_when_nonzero(a, f)}


# --------------------------------------------------------------------------
# Rolling-origin backtest
# --------------------------------------------------------------------------
def rolling_origin_backtest(series: pd.Series, fit_predict, horizons=None,
                            min_train=None, step=None) -> pd.DataFrame:
    """Walk forward through history. At each origin, use ONLY the past.

    series      : indexed by period (sorted), the actuals
    fit_predict : f(train_series, h) -> forecast for h periods ahead

    Returns one row per (origin, horizon) with actual, forecast and error. This is the
    only honest way to answer "how wrong is this model", and it is what every confidence
    score on every page is built from.
    """
    horizons = horizons or config.BACKTEST_HORIZONS_MONTHS
    min_train = min_train or config.BACKTEST_MIN_TRAIN_MONTHS
    step = step or config.BACKTEST_ORIGIN_STEP_MONTHS
    s = series.dropna().sort_index()
    rows = []
    for i in range(min_train, len(s), step):
        train = s.iloc[:i]
        for h in horizons:
            if i + h - 1 >= len(s):
                continue
            try:
                f = fit_predict(train, h)
            except Exception as e:
                rows.append({"origin": s.index[i - 1], "horizon": h, "actual": np.nan,
                             "forecast": np.nan, "error": np.nan, "failed": str(e)})
                continue
            a = float(s.iloc[i + h - 1])
            # origin = last period the model was allowed to see.
            # target = the period actually being predicted. These are NOT the same period
            # and mixing them up shifts every actual-vs-forecast row by h months.
            rows.append({"origin": s.index[i - 1], "target_period": s.index[i + h - 1],
                         "horizon": h, "actual": a, "forecast": float(f),
                         "error": float(f) - a, "failed": None})
    return pd.DataFrame(rows)


def summarize_backtest(bt: pd.DataFrame) -> pd.DataFrame:
    if bt.empty:
        return pd.DataFrame(columns=["horizon", "n", "mae", "wape", "bias"])
    out = []
    for h, g in bt.dropna(subset=["actual", "forecast"]).groupby("horizon"):
        out.append({"horizon": h} | score(g["actual"], g["forecast"]))
    return pd.DataFrame(out)


# --------------------------------------------------------------------------
# Prediction intervals — from measured residuals, not a normality assumption
# --------------------------------------------------------------------------
def prediction_intervals(bt: pd.DataFrame, point: float, horizon: int,
                         levels=None) -> dict:
    """Empirical interval: take the backtest residuals AT THIS HORIZON and use their
    quantiles around the point forecast.

    Why not mean +/- 1.96*sd: turnover and fallout residuals are skewed and horizon-
    dependent. The residuals already contain that shape, so use them directly. A range
    from real history is something HR can defend; a normal assumption is not.
    """
    levels = levels or config.PREDICTION_INTERVALS
    # An empty backtest has no columns at all — a short series produces one. Guard before
    # touching bt["horizon"] or a thin station takes the whole run down.
    if bt is None or bt.empty or "horizon" not in bt.columns:
        return {"point": point, "horizon": horizon, "n_residuals": 0, "intervals": {},
                "note": "no backtest residuals at this level — no defensible range can be given"}
    # The backtest only runs at config.BACKTEST_HORIZONS_MONTHS. Asking for a horizon it
    # did not test must NOT return an empty range — use the nearest tested horizon and say so.
    tested = sorted(bt["horizon"].dropna().unique()) if not bt.empty else []
    used = horizon
    if tested and horizon not in tested:
        used = min(tested, key=lambda t: abs(t - horizon))
    res = bt.loc[bt["horizon"].eq(used), "error"].dropna()
    out = {"point": point, "horizon": horizon, "horizon_used": used,
           "n_residuals": int(len(res)), "intervals": {}}
    if used != horizon:
        out["note"] = f"range taken from the nearest backtested horizon ({used}, not {horizon})"
    if len(res) < config.PI_MIN_RESIDUALS:
        out["note"] = (f"only {len(res)} historical residual(s) at horizon {horizon} — "
                       f"need {config.PI_MIN_RESIDUALS} for a defensible range")
        return out
    for lv in levels:
        lo_q, hi_q = (1 - lv) / 2, 1 - (1 - lv) / 2
        lo = point - float(res.quantile(hi_q))
        hi = point - float(res.quantile(lo_q))
        out["intervals"][f"{int(lv*100)}%"] = {"low": max(0.0, round(lo, 1)), "high": round(hi, 1)}
    return out


def interval_coverage(bt: pd.DataFrame, level: float = 0.80) -> float:
    """Did the stated range actually contain the actual that often? Checks the checker."""
    res = bt.dropna(subset=["actual", "forecast"])
    if res.empty:
        return np.nan
    lo_q, hi_q = (1 - level) / 2, 1 - (1 - level) / 2
    hits = []
    for h, g in res.groupby("horizon"):
        e = g["error"]
        lo, hi = e.quantile(lo_q), e.quantile(hi_q)
        hits.append(((g["forecast"] - g["actual"]).between(lo, hi)).mean())
    return float(np.mean(hits))


# --------------------------------------------------------------------------
# Confidence — derived, never assigned
# --------------------------------------------------------------------------
def confidence(bt_summary: pd.DataFrame, n_events: int, horizon: int,
               completeness: float, extra_penalties: dict | None = None) -> dict:
    """Return {label, accuracy_pct, drivers, explanation}.

    'High/Medium/Low' alone is not enough to act on, so an accuracy number rides with it:
        accuracy_pct = (1 - WAPE at this horizon) * 100
    i.e. "this model has been right to within X% at this horizon, historically".

    Any missing ingredient => Unknown + the reason. Never a default, never a guess.
    """
    reasons, drivers = [], {}
    if bt_summary is None or bt_summary.empty:
        return {"label": config.CONFIDENCE_UNKNOWN_LABEL, "accuracy_pct": None, "drivers": {},
                "explanation": "No backtest was possible — not enough history to test this model."}
    row = bt_summary.loc[bt_summary["horizon"] == horizon]
    if row.empty:
        row = bt_summary.iloc[[-1]]
        reasons.append(f"no backtest at horizon {horizon}; used horizon {int(row['horizon'].iloc[0])}")
    w = float(row["wape"].iloc[0])
    drivers["backtest_wape"] = round(w, 3)
    drivers["backtest_points"] = int(row["n"].iloc[0])
    drivers["events_in_history"] = n_events
    drivers["horizon_periods"] = horizon
    drivers["data_completeness"] = round(completeness, 3)

    if np.isnan(w):
        return {"label": config.CONFIDENCE_UNKNOWN_LABEL, "accuracy_pct": None, "drivers": drivers,
                "explanation": "Backtest produced no comparable actuals — accuracy is unknown."}

    label = config.CONFIDENCE_UNKNOWN_LABEL
    for name, lo, hi in config.CONFIDENCE_BANDS:
        if lo <= w < hi:
            label = name
            break

    order = ["Low", "Medium", "High"]
    def demote(why):
        nonlocal label
        if label in order and order.index(label) > 0:
            label = order[order.index(label) - 1]
        reasons.append(why)

    if n_events < config.MIN_EVENTS_FOR_LEVEL:
        demote(f"only {n_events} historical events at this level (need {config.MIN_EVENTS_FOR_LEVEL})")
    if horizon > config.CONFIDENCE_FAR_HORIZON:
        demote(f"the forecast is {horizon} periods ahead")
    if completeness < config.CONFIDENCE_MIN_COMPLETENESS:
        demote(f"{(1-completeness):.0%} of the input rows for this level are incomplete")
    for why, hit in (extra_penalties or {}).items():
        if hit:
            demote(why)

    raw_acc = (1 - w) * 100
    acc = round(float(np.clip(raw_acc, 0.0, 100.0)), 1)
    if raw_acc < 0:
        reasons.append("WAPE exceeded 100%, so the displayed accuracy score is floored at 0%")
    expl = (f"{label} confidence: historical accuracy score {acc:.1f}% "
            f"({drivers['backtest_points']} backtested periods, WAPE {w:.1%}) at a "
            f"{horizon}-period horizon on {n_events} historical events.")
    if reasons:
        expl += " Reduced because " + "; ".join(reasons) + "."
    return {"label": label, "accuracy_pct": acc, "drivers": drivers, "explanation": expl}


def choose_level(counts_by_grain: dict[str, int]) -> tuple[str, str]:
    """Walk config.FALLBACK_LADDER and return the finest grain with enough history."""
    for grain in config.FALLBACK_LADDER:
        key = "+".join(grain)
        if counts_by_grain.get(key, 0) >= config.MIN_EVENTS_FOR_LEVEL:
            return key, f"used {key} ({counts_by_grain[key]} events)"
    key = "company"
    return key, ("fell back to company-wide — no finer level had "
                 f"{config.MIN_EVENTS_FOR_LEVEL}+ events")
