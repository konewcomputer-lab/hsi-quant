"""Condition builders: registry entry -> boolean day series (plan-v1.1 §3, M2).

Discipline enforced here:
- strictly backward-looking (rolling windows only; Donchian/slope use shift(1))
- regime conditions use expanding percentiles ONLY (features.indicators.expanding_pct_rank)
- no condition may be True before its registry warmup_days (hard clip at the end)
- output dtype is bool with no NaN
"""

import pandas as pd

from features import indicators as ind


def _cross(state: pd.Series, valid: pd.Series, up: bool) -> pd.Series:
    prev = state.shift(1, fill_value=False)
    ok = valid & valid.shift(1, fill_value=False)
    return (state & ~prev & ok) if up else (~state & prev & ok)


def _ma_cross(close, fast, slow, up):
    ma_f, ma_s = ind.sma(close, fast), ind.sma(close, slow)
    valid = ma_f.notna() & ma_s.notna()
    return _cross(ma_f > ma_s, valid, up)


def _ma_state(close, fast, slow):
    ma_f, ma_s = ind.sma(close, fast), ind.sma(close, slow)
    return (ma_f > ma_s).fillna(False)


def _rsi_cross(close, n, level, below):
    rsi = ind.rsi_wilder(close, n)
    prev = rsi.shift(1)
    valid = rsi.notna() & prev.notna()
    if below:
        return (rsi < level) & (prev >= level) & valid
    return (rsi > level) & (prev <= level) & valid


def _rsi_state(close, n, level, below):
    rsi = ind.rsi_wilder(close, n)
    return (rsi < level if below else rsi > level).fillna(False)


def _macd_cross(close, fast, slow, signal, up):
    line, sig, _ = ind.macd(close, fast, slow, signal)
    valid = line.notna() & sig.notna()
    return _cross(line > sig, valid, up)


def _macd_state(close, fast, slow, signal):
    line, sig, _ = ind.macd(close, fast, slow, signal)
    return (line > sig).fillna(False)


def _bb_meanrev(close, n, k, long_side):
    _, upper, lower, _, _ = ind.bollinger(close, n, k)
    prev_c, prev_u, prev_l = close.shift(1), upper.shift(1), lower.shift(1)
    ok = upper.notna() & lower.notna() & (upper > lower)
    ok = ok & prev_u.notna() & prev_l.notna() & (prev_u > prev_l)
    if long_side:
        return (close < lower) & (prev_c >= prev_l) & ok
    return (close > upper) & (prev_c <= prev_u) & ok


def _bb_squeeze(close, n, k, sq_n, sq_lag, long_side):
    _, upper, lower, _, bw = ind.bollinger(close, n, k)
    sq = ind.squeeze_on(bw, sq_n)
    sq_recent = sq.copy()
    for i in range(1, sq_lag + 1):
        sq_recent = sq_recent | sq.shift(i, fill_value=False)
    if long_side:
        return (close > upper) & sq_recent
    return (close < lower) & sq_recent


def _stoch_state(close, high, low, n, smooth, level, below):
    k = ind.stochastic(close, high, low, n, smooth)
    return (k < level if below else k > level).fillna(False)


def _cci_state(close, high, low, n, level, below):
    cci = ind.cci(close, high, low, n)
    return (cci < level if below else cci > level).fillna(False)


def _wr_state(close, high, low, n, level, below):
    wr = ind.williams_r(close, high, low, n)
    return (wr < level if below else wr > level).fillna(False)


def _donchian_break(close, n, up):
    upper, lower = ind.donchian_prior(close, n)
    valid = upper.notna() & lower.notna()
    return ((close > upper) & valid) if up else ((close < lower) & valid)


def _atr_pct_expanding(close, high, low, n, min_periods, pct, above):
    atr_pct = ind.atr_wilder(close, high, low, n) / close
    rank = ind.expanding_pct_rank(atr_pct, min_periods)
    return (rank > pct) if above else (rank < 1.0 - pct)


def _adx_state(close, high, low, n, threshold):
    return (ind.adx_wilder(close, high, low, n) > threshold).fillna(False)


def _ema_cross(close, fast, slow, up):
    e_f, e_s = ind.ema(close, fast), ind.ema(close, slow)
    valid = e_f.notna() & e_s.notna()
    return _cross(e_f > e_s, valid, up)


def _ma200_slope(close, n, lag):
    ma = ind.sma(close, n)
    prev = ma.shift(lag)
    valid = ma.notna() & prev.notna()
    return (ma > prev).fillna(False) & valid


def _vol_pct_expanding(close, n, min_periods, pct, above):
    vol = ind.rolling_vol(close, n)
    rank = ind.expanding_pct_rank(vol, min_periods)
    return (rank > pct) if above else (rank < 1.0 - pct)


def _price_vs_ma(close, n, above):
    ma = ind.sma(close, n)
    return ((close > ma) if above else (close < ma)).fillna(False)


KINDS = {
    "ma_cross_up": lambda p, c, h, lo: _ma_cross(c, p["fast"], p["slow"], True),
    "ma_cross_down": lambda p, c, h, lo: _ma_cross(c, p["fast"], p["slow"], False),
    "ma_state_up": lambda p, c, h, lo: _ma_state(c, p["fast"], p["slow"]),
    "rsi_cross_below": lambda p, c, h, lo: _rsi_cross(c, p["n"], p["lo"], below=True),
    "rsi_cross_above": lambda p, c, h, lo: _rsi_cross(c, p["n"], p["hi"], below=False),
    "rsi_state_below": lambda p, c, h, lo: _rsi_state(c, p["n"], p["lo"], below=True),
    "rsi_state_above": lambda p, c, h, lo: _rsi_state(c, p["n"], p["hi"], below=False),
    "macd_cross_up": lambda p, c, h, lo: _macd_cross(c, p["fast"], p["slow"], p["signal"], True),
    "macd_cross_down": lambda p, c, h, lo: _macd_cross(c, p["fast"], p["slow"], p["signal"], False),
    "macd_state_up": lambda p, c, h, lo: _macd_state(c, p["fast"], p["slow"], p["signal"]),
    "bb_meanrev_long": lambda p, c, h, lo: _bb_meanrev(c, p["n"], p["k"], True),
    "bb_meanrev_short": lambda p, c, h, lo: _bb_meanrev(c, p["n"], p["k"], False),
    "bb_squeeze_long": lambda p, c, h, lo: _bb_squeeze(
        c, p["n"], p["k"], p["sq_n"], p["sq_lag"], True
    ),
    "bb_squeeze_short": lambda p, c, h, lo: _bb_squeeze(
        c, p["n"], p["k"], p["sq_n"], p["sq_lag"], False
    ),
    "stoch_state_below": lambda p, c, h, lo: _stoch_state(
        c, h, lo, p["n"], p["smooth"], p["lo"], below=True
    ),
    "stoch_state_above": lambda p, c, h, lo: _stoch_state(
        c, h, lo, p["n"], p["smooth"], p["hi"], below=False
    ),
    "cci_state_below": lambda p, c, h, lo: _cci_state(c, h, lo, p["n"], p["lo"], below=True),
    "cci_state_above": lambda p, c, h, lo: _cci_state(c, h, lo, p["n"], p["hi"], below=False),
    "wr_state_below": lambda p, c, h, lo: _wr_state(c, h, lo, p["n"], p["lo"], below=True),
    "wr_state_above": lambda p, c, h, lo: _wr_state(c, h, lo, p["n"], p["hi"], below=False),
    "donchian_break_up": lambda p, c, h, lo: _donchian_break(c, p["n"], True),
    "donchian_break_down": lambda p, c, h, lo: _donchian_break(c, p["n"], False),
    "atr_pct_expanding_above": lambda p, c, h, lo: _atr_pct_expanding(
        c, h, lo, p["n"], p["min_periods"], p["pct"], above=True
    ),
    "atr_pct_expanding_below": lambda p, c, h, lo: _atr_pct_expanding(
        c, h, lo, p["n"], p["min_periods"], p["pct"], above=False
    ),
    "adx_state_above": lambda p, c, h, lo: _adx_state(c, h, lo, p["n"], p["threshold"]),
    "ema_cross_up": lambda p, c, h, lo: _ema_cross(c, p["fast"], p["slow"], True),
    "ema_cross_down": lambda p, c, h, lo: _ema_cross(c, p["fast"], p["slow"], False),
    "ma200_slope_up": lambda p, c, h, lo: _ma200_slope(c, p["n"], p["lag"]),
    "vol_pct_expanding_above": lambda p, c, h, lo: _vol_pct_expanding(
        c, p["n"], p["min_periods"], p["pct"], above=True
    ),
    "vol_pct_expanding_below": lambda p, c, h, lo: _vol_pct_expanding(
        c, p["n"], p["min_periods"], p["pct"], above=False
    ),
    "price_above_ma": lambda p, c, h, lo: _price_vs_ma(c, p["n"], True),
    "price_below_ma": lambda p, c, h, lo: _price_vs_ma(c, p["n"], False),
}


def build_condition(entry: dict, close: pd.Series, high=None, low=None) -> pd.Series:
    """Build one registry entry as a boolean day series on the given frame."""
    kind = entry["kind"]
    if kind not in KINDS:
        raise KeyError(f"unimplemented kind: {kind}")
    if high is None or low is None:
        high = close if high is None else high
        low = close if low is None else low
        if kind in ("stoch_state_below", "stoch_state_above", "cci_state_below",
                    "cci_state_above", "wr_state_below", "wr_state_above",
                    "atr_pct_expanding_above", "atr_pct_expanding_below", "adx_state_above"):
            raise ValueError(f"kind {kind} requires real high/low series")
    if not (close.index.equals(high.index) and close.index.equals(low.index)):
        raise ValueError("close/high/low must share one aligned index")
    out = KINDS[kind](entry["params"], close, high, low)
    out = out.fillna(False).astype(bool)
    warmup = int(entry["warmup_days"])
    if warmup > 0:
        out.iloc[:warmup] = False  # hard warm-up clip (defense in depth)
    return out
