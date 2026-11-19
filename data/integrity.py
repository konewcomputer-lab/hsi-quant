"""Integrity checks for daily OHLCV frames + cross-source reconciliation (M1, plan §2/§8)."""

import numpy as np
import pandas as pd


def ohlc_integrity(df: pd.DataFrame) -> dict:
    """Count-based anomaly audit; never raises on bad rows, only counts them."""
    close = df["close"]
    open_ = df.get("open")
    high = df.get("high")
    low = df.get("low")
    res: dict = {"rows": int(len(df))}
    res["duplicate_dates"] = int(df.index.duplicated().sum())
    diffs = df.index.to_series().diff().dropna()
    res["non_monotonic_dates"] = int((diffs <= pd.Timedelta(0)).sum())
    res["nan_close"] = int(close.isna().sum())
    res["nonpos_close"] = int((close <= 0).sum())
    if low is not None and high is not None:
        m = low.notna() & high.notna()
        res["low_gt_high"] = int((low[m] > high[m]).sum())
    if open_ is not None:
        res["nan_open"] = int(open_.isna().sum())
        m = open_.notna()
        res["zero_open"] = int((open_[m] == 0).sum())
        res["nonpos_open"] = int((open_[m] <= 0).sum())
        mc = open_.notna() & close.notna()
        res["open_eq_close"] = int((open_[mc] == close[mc]).sum())
        if low is not None and high is not None:
            mo = open_.notna() & high.notna() & low.notna()
            res["open_out_of_lo_hi"] = int(((open_[mo] > high[mo]) | (open_[mo] < low[mo])).sum())
    ret = close.pct_change()
    res["extreme_move_days_gt5pct"] = int((ret.abs() > 0.05).sum())
    res["extreme_move_days_gt10pct"] = int((ret.abs() > 0.10).sum())
    res["top10_abs_moves"] = [
        {"date": str(ts.date()), "pct": round(float(v) * 100.0, 2)}
        for ts, v in ret.abs().nlargest(10).items()
    ]
    vol = df.get("volume")
    if vol is not None:
        res["volume_zero_rows"] = int((vol == 0).sum())
        res["volume_nan_rows"] = int(vol.isna().sum())
        res["volume_positive_rows"] = int((vol > 0).sum())
    return res


def open_quality(df: pd.DataFrame) -> dict:
    """Open-price quality for S1 t+1-open execution mode (plan-v1.1 §8)."""
    open_ = df.get("open")
    if open_ is None or not open_.notna().any():
        return {"available": False}
    close = df["close"]
    high = df.get("high")
    low = df.get("low")
    res: dict = {
        "available": True,
        "open_rows": int(open_.notna().sum()),
        "zero_or_nonpos": int((open_.dropna() <= 0).sum()),
    }
    if high is not None and low is not None:
        m = open_.notna() & high.notna() & low.notna()
        res["open_out_of_lo_hi"] = int(((open_[m] > high[m]) | (open_[m] < low[m])).sum())
    prev_close = close.shift(1)
    m = open_.notna() & prev_close.notna()
    gap = open_[m] / prev_close[m] - 1.0
    if len(gap):
        res["open_eq_prev_close"] = int((gap == 0).sum())
        res["abs_gap_median_bp"] = float(gap.abs().median() * 1e4)
        res["abs_gap_p95_bp"] = float(gap.abs().quantile(0.95) * 1e4)
        res["abs_gap_max_bp"] = float(gap.abs().max() * 1e4)
        res["abs_gap_max_date"] = str(gap.abs().idxmax().date())
    return res


def source_diff(a: pd.DataFrame, b: pd.DataFrame, col: str = "close") -> dict:
    """Reconcile two sources on common dates (plan §2 cross-source check)."""
    common = a.index.intersection(b.index)
    only_a = a.index.difference(b.index)
    only_b = b.index.difference(a.index)
    out: dict = {
        "common_days": int(len(common)),
        "only_in_a": int(len(only_a)),
        "only_in_b": int(len(only_b)),
    }
    if len(only_a):
        out["only_in_a_range"] = [str(only_a.min().date()), str(only_a.max().date())]
    if len(only_b):
        out["only_in_b_range"] = [str(only_b.min().date()), str(only_b.max().date())]
    if len(common) < 2:
        return out
    x = a.loc[common, col].astype("float64")
    y = b.loc[common, col].astype("float64")
    rel = (x - y).abs() / x.where(x != 0, np.nan)
    out["mean_abs_diff_bp"] = float(np.nanmean(rel) * 1e4)
    out["median_abs_diff_bp"] = float(np.nanmedian(rel) * 1e4)
    out["max_abs_diff_bp"] = float(np.nanmax(rel) * 1e4)
    out["max_abs_diff_date"] = str(rel.idxmax().date()) if rel.notna().any() else None
    out["pct_days_gt_1bp"] = float(np.nanmean(rel > 1e-4) * 100.0)
    out["pct_days_gt_10bp"] = float(np.nanmean(rel > 1e-3) * 100.0)
    out["corr"] = float(x.corr(y))
    return out
