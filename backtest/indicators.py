"""Minimal baseline indicators for m1b (plan-v1.1 §3 main-indicator set).

NOT the M2 condition registry: only the five user-locked main indicators,
locked parameters (RSI n=9, MA pairs 10/20 + 20/50, MACD 12/26/9, BB 20/2s).
Secondary indicators (Stochastic/CCI/Williams/Donchian/ATR/ADX/regime) arrive
with M2's YAML registry. All functions are NaN-safe during warm-up.
"""

import pandas as pd

TRADING_DAYS = 252


def sma(close: pd.Series, n: int) -> pd.Series:
    return close.rolling(n, min_periods=n).mean()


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
