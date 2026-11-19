"""Backward-compat re-export: indicator primitives moved to the features layer (M2).

m1b modules and tests keep importing backtest.indicators unchanged.
"""

from features.indicators import bollinger, macd, rsi_wilder, sma, squeeze_on

__all__ = ["sma", "rsi_wilder", "macd", "bollinger", "squeeze_on"]
