"""Pre-registered baseline strategies (m1b; plan-v1.1 §3 main indicators).

Every trigger is a close-based boolean day series on ^HSI, NaN-safe: no trigger
during indicator warm-up. Long-short mirrors the short trigger.

Note: MACD "signal cross" and "hist flip" are the SAME event
(hist = line - signal), so one strategy covers both user wordings.
"""

import pandas as pd

from backtest import indicators


def ma_cross_triggers(close: pd.Series, fast: int, slow: int):
    ma_f = indicators.sma(close, fast)
    ma_s = indicators.sma(close, slow)
    valid = ma_f.notna() & ma_s.notna()
    state = ma_f > ma_s  # NaN comparisons are False -> no warm-up state
    prev = state.shift(1, fill_value=False)
    ok = valid & valid.shift(1, fill_value=False)
    return (state & ~prev & ok), (~state & prev & ok)


def rsi_reversion_triggers(close: pd.Series, n: int = 9, lo: float = 30.0, hi: float = 70.0):
    rsi = indicators.rsi_wilder(close, n)
    prev = rsi.shift(1)
    valid = rsi.notna() & prev.notna()
    trig_long = (rsi < lo) & (prev >= lo) & valid
    trig_short = (rsi > hi) & (prev <= hi) & valid
    return trig_long, trig_short


def macd_triggers(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9):
    line, sig, _ = indicators.macd(close, fast, slow, signal)
    valid = line.notna() & sig.notna()
    state = line > sig
    prev = state.shift(1, fill_value=False)
    ok = valid & valid.shift(1, fill_value=False)
    return (state & ~prev & ok), (~state & prev & ok)


def bb_meanrev_triggers(close: pd.Series, n: int = 20, k: float = 2.0):
    _, upper, lower, _, _ = indicators.bollinger(close, n, k)
    prev_c = close.shift(1)
    prev_u = upper.shift(1)
    prev_l = lower.shift(1)
    ok = upper.notna() & lower.notna() & (upper > lower)
    ok = ok & prev_u.notna() & prev_l.notna() & (prev_u > prev_l)
    trig_long = (close < lower) & (prev_c >= prev_l) & ok
    trig_short = (close > upper) & (prev_c <= prev_u) & ok
    return trig_long, trig_short


def bb_squeeze_triggers(
    close: pd.Series, n: int = 20, k: float = 2.0, sq_n: int = 20, sq_lag: int = 1
):
    _, upper, lower, _, bw = indicators.bollinger(close, n, k)
    sq = indicators.squeeze_on(bw, sq_n)
    sq_recent = sq.copy()
    for i in range(1, sq_lag + 1):
        sq_recent = sq_recent | sq.shift(i, fill_value=False)
    trig_long = (close > upper) & sq_recent
    trig_short = (close < lower) & sq_recent
    return trig_long, trig_short


def _t_ma10_20(close):
    return ma_cross_triggers(close, 10, 20)


def _t_ma20_50(close):
    return ma_cross_triggers(close, 20, 50)


def _t_rsi9(close):
    return rsi_reversion_triggers(close, n=9, lo=30.0, hi=70.0)


def _t_macd(close):
    return macd_triggers(close, 12, 26, 9)


def _t_bb_meanrev(close):
    return bb_meanrev_triggers(close, 20, 2.0)


def _t_bb_squeeze(close):
    return bb_squeeze_triggers(close, 20, 2.0, sq_n=20, sq_lag=1)


STRATEGIES = {
    "ma10_20": _t_ma10_20,
    "ma20_50": _t_ma20_50,
    "rsi9_30_70": _t_rsi9,
    "macd_12_26_9": _t_macd,
    "bb_meanrev_20_2": _t_bb_meanrev,
    "bb_squeeze_20_2": _t_bb_squeeze,
}
