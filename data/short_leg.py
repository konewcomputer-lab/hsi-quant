"""Synthetic daily -1x reset inverse tracker (short leg, plan-v1.1 §9).

Pre-registered convention (do not change without Qoder sign-off):
    r_short(t) = -r_index(t) - annual_fee / 252
    NAV(t) = NAV(t-1) * (1 + r_short(t)), NAV(first date) = 1.0

Fee anchors (v1.2 ruling 2026-11-19, regime-conditional, disclosure-not-selection):
    headline_3yr = 1.0%/yr   (3yr headline slice; M1 2023+ empirical -0.82% + buffer)
    wf_default   = 2.5%/yr    (full-history walk-forward default; M1 full-window -2.53%)
    pessimistic  = 3.0%/yr    (top of the 0.5-3.0% sensitivity battery)
All three anchors are reported side by side. Compounding is strictly daily-reset:
NEVER reduce this to "-cumulative index return"; volatility decay is the point.
"""

import pandas as pd

TRADING_DAYS = 252
FEE_ANCHORS = {"headline_3yr": 0.010, "wf_default": 0.025, "pessimistic": 0.030}
FEE_ANNUAL_DEFAULT = FEE_ANCHORS["wf_default"]
FEE_ANNUAL_SENSITIVITY = (0.005, 0.0075, 0.010, 0.015, 0.020, 0.025, 0.030)
M1_EMPIRICAL_FULL_WINDOW = -0.0253  # 7300.HK 2017-03..2026-11 realized drag
FEE_M1_SNAPSHOT = 0.0125  # v1.1 default actually used in the committed m1-report.md
# v1.1-era band, kept only so ops.m1_integrity reproduces the M1 report as committed.
FEE_ANNUAL_BAND_M1 = (0.010, 0.015)


def synth_inverse_nav(
    index_close: pd.Series, annual_fee: float = FEE_ANNUAL_DEFAULT, trading_days: int = TRADING_DAYS
) -> pd.Series:
    if index_close.index.has_duplicates:
        raise ValueError("index_close has duplicate dates")
    close = index_close.sort_index().astype("float64")
    r = close.pct_change()
    fee_d = annual_fee / trading_days
    factor = 1.0 - r - fee_d
    if (factor.dropna() <= 0.0).any():
        raise ValueError("non-positive daily factor: inputs unreasonable for a -1x product")
    return factor.fillna(1.0).cumprod()
