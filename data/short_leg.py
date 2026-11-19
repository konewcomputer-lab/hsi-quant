"""Synthetic daily -1x reset inverse tracker (short leg, plan-v1.1 §9).

Pre-registered convention (do not change without Qoder sign-off):
    r_short(t) = -r_index(t) - annual_fee / 252
    NAV(t) = NAV(t-1) * (1 + r_short(t)), NAV(first date) = 1.0

annual_fee pre-registered band 1.0%-1.5% (plan §9); default midpoint 1.25%.
§9 sensitivity battery: 0.5%-2.0%/yr. Compounding is strictly daily-reset:
NEVER reduce this to "-cumulative index return"; volatility decay is the point
(plan §9: L-bucket short decay eating the edge is a finding, not a bug).
"""

import pandas as pd

TRADING_DAYS = 252
FEE_ANNUAL_BAND = (0.010, 0.015)
FEE_ANNUAL_DEFAULT = 0.0125
FEE_ANNUAL_SENSITIVITY = (0.005, 0.010, 0.0125, 0.015, 0.020)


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
