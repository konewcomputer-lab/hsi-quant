"""Indicator primitives for the condition library (plan-v1.1 §3, M2).

Main-indicator functions (sma/rsi_wilder/macd/bollinger/squeeze_on) moved here
from backtest/indicators.py (m1b); backtest/indicators.py re-exports them.
Secondary-indicator primitives added for M2. All functions are NaN-safe during
warm-up and strictly backward-looking.
"""

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def sma(close: pd.Series, n: int) -> pd.Series:
    return close.rolling(n, min_periods=n).mean()


def ema(close: pd.Series, span: int) -> pd.Series:
    return close.ewm(span=span, adjust=False, min_periods=span).mean()


def rsi_wilder(close: pd.Series, n: int = 9) -> pd.Series:
    """Wilder RSI via ewm(alpha=1/n). Flat series stay NaN (no trigger)."""
    diff = close.diff()
    gain = diff.clip(lower=0.0)
    loss = (-diff).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    avg_loss = loss.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9):
    """MACD line = EMA(fast) - EMA(slow); signal = EMA(signal) of line; hist = line - signal.

    Note: "signal cross" and "hist flip" are the same event (hist sign = line vs signal).
    """
    ema_fast = close.ewm(span=fast, adjust=False, min_periods=slow).mean()
    ema_slow = close.ewm(span=slow, adjust=False, min_periods=slow).mean()
    line = ema_fast - ema_slow
    sig = line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    return line, sig, line - sig


def bollinger(close: pd.Series, n: int = 20, k: float = 2.0):
    """Population-std bands (TA convention, ddof=0). Flat windows -> sd=0 -> %B NaN-safe."""
    mid = sma(close, n)
    sd = close.rolling(n, min_periods=n).std(ddof=0)
    upper = mid + k * sd
    lower = mid - k * sd
    pct_b = (close - lower) / (upper - lower)
    bw = (upper - lower) / mid
    return mid, upper, lower, pct_b, bw


def squeeze_on(bw: pd.Series, n: int = 20) -> pd.Series:
    """Bandwidth at/below its trailing n-day minimum = tightest month (pre-registered)."""
    prior_min = bw.shift(1).rolling(n, min_periods=n).min()
    return bw <= prior_min


def stochastic(close: pd.Series, high: pd.Series, low: pd.Series, n: int = 14, smooth: int = 3):
    """Slow %K: raw %K smoothed by `smooth` (TA convention)."""
    hh = high.rolling(n, min_periods=n).max()
    ll = low.rolling(n, min_periods=n).min()
    raw_k = 100.0 * (close - ll) / (hh - ll)
    return raw_k.rolling(smooth, min_periods=smooth).mean()


def cci(close: pd.Series, high: pd.Series, low: pd.Series, n: int = 20) -> pd.Series:
    """Commodity Channel Index with the standard 0.015 constant."""
    tp = (high + low + close) / 3.0
    ma = tp.rolling(n, min_periods=n).mean()
    mad = tp.rolling(n, min_periods=n).apply(
        lambda w: float(np.mean(np.abs(w - w.mean()))), raw=True
    )
    return (tp - ma) / (0.015 * mad)


def williams_r(close: pd.Series, high: pd.Series, low: pd.Series, n: int = 14) -> pd.Series:
    hh = high.rolling(n, min_periods=n).max()
    ll = low.rolling(n, min_periods=n).min()
    return -100.0 * (hh - close) / (hh - ll)


def donchian_prior(close: pd.Series, n: int = 20):
    """Prior n-day max/min EXCLUDING today (no lookahead by construction)."""
    upper = close.shift(1).rolling(n, min_periods=n).max()
    lower = close.shift(1).rolling(n, min_periods=n).min()
    return upper, lower


def true_range(close: pd.Series, high: pd.Series, low: pd.Series) -> pd.Series:
    prev_c = close.shift(1)
    return pd.concat(
        [high - low, (high - prev_c).abs(), (low - prev_c).abs()], axis=1
    ).max(axis=1)


def atr_wilder(close: pd.Series, high: pd.Series, low: pd.Series, n: int = 14) -> pd.Series:
    return true_range(close, high, low).ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()


def adx_wilder(close: pd.Series, high: pd.Series, low: pd.Series, n: int = 14) -> pd.Series:
    atr = atr_wilder(close, high, low, n)
    up, down = high.diff(), -low.diff()
    plus_dm = up.where((up > down) & (up > 0.0), 0.0)
    minus_dm = down.where((down > up) & (down > 0.0), 0.0)
    plus_di = 100.0 * plus_dm.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean() / atr
    minus_di = 100.0 * minus_dm.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean() / atr
    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di)
    return dx.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()


def expanding_pct_rank(s: pd.Series, min_periods: int) -> pd.Series:
    """Percentile of today's value vs the ENTIRE past (inclusive day t).

    Regime-legal per plan §2/§3: expanding-only, never a forward or centered window.
    """
    return s.expanding(min_periods=min_periods).rank(pct=True)


def rolling_vol(close: pd.Series, n: int = 200) -> pd.Series:
    """Rolling n-day stdev of daily returns (the raw input of vol-percentile regimes)."""
    return close.pct_change().rolling(n, min_periods=n).std(ddof=0)
