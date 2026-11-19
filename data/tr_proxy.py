"""Synthetic total-return proxy (plan-v1.1 §8: pre-2000 fallback, labeled).

Used ONLY where 2800.HK adjusted close is unavailable (2800 listed 1999-11).
Convention: TR(t) = TR(t-1) * (1 + r_price(t) + annual_yield/252), TR(first) = 1.0.
Yield 3.5%/yr is a labeled assumption pending Qoder confirmation: plan §8 keeps
real 2800 adjusted close as the primary TR benchmark; this is the labeled fallback.
"""

import pandas as pd

TRADING_DAYS = 252
YIELD_DEFAULT = 0.035


def synthetic_tr(
    price_close: pd.Series, annual_yield: float = YIELD_DEFAULT, trading_days: int = TRADING_DAYS
) -> pd.Series:
    close = price_close.sort_index().astype("float64")
    r = close.pct_change()
    growth = r + annual_yield / trading_days
    # first date is the NAV baseline (1.0, no accrual); NaN first return -> 0 growth
    return (1.0 + growth.fillna(0.0)).cumprod()
