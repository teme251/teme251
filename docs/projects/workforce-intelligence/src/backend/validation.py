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


def mae(a, f):   return float(np.mean(np.abs(np.asarray(a, float) - np.asarray(f, float))))
def rmse(a, f):  return float(np.sqrt(np.mean((np.asarray(a, float) - np.asarray(f, float)) ** 2)))
def bias(a, f):  return float(np.mean(np.asarray(f, float) - np.asarray(a, float)))


def wape(actual, forecast) -> float:
    """Weighted absolute percentage error: sum|a-f| / sum|a|."""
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


def rolling_origin_backtest(series: pd.Series, fit_predict, horizons=None,
                            min_train=None, step=None) -> pd.DataFrame:
    """Walk forward through history; each forecast uses only the prior observations."""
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


def prediction_intervals(bt: pd.DataFrame, point: float, horizon: int,
                         levels=None) -> dict:
    """Empirical intervals from measured backtest residuals at the requested horizon."""
    levels = levels or config.PREDICTION_INTERVALS
    if bt is None or bt.empty or "horizon" not in bt.columns:
        return {"point": point, "horizon": horizon, "n_residuals": 0, "intervals": {},
                "note": "no backtest residuals at this level — no defensible range can be given"}
    tested = sorted(bt["horizon"].dropna().unique())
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
    """Measure how often an empirical interval contains the actual value."""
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


def confidence(bt_summary: pd.DataFrame, n_events: int, horizon: int,
               completeness: float, extra_penalties: dict | None = None) -> dict:
    """Derive a confidence label from measured backtest error and data completeness."""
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
    """Walk the fallback ladder and return the finest grain with enough history."""
    for grain in config.FALLBACK_LADDER:
        key = "+".join(grain)
        if counts_by_grain.get(key, 0) >= config.MIN_EVENTS_FOR_LEVEL:
            return key, f"used {key} ({counts_by_grain[key]} events)"
    key = "company"
    return key, ("fell back to company-wide — no finer level had "
                 f"{config.MIN_EVENTS_FOR_LEVEL}+ events")
