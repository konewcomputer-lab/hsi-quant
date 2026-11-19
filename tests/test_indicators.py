"""Indicator unit tests: known answers on synthetic data, no-lookahead assertions."""

import numpy as np
import pandas as pd
import pytest

from backtest import baselines, indicators


def _idx(n):
    return pd.date_range("2024-01-01", periods=n, freq="D")


def test_sma_known_values():
    close = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], index=_idx(6))
    ma3 = indicators.sma(close, 3)
    assert pd.isna(ma3.iloc[1])
    assert ma3.iloc[2] == pytest.approx(2.0)
    assert ma3.iloc[5] == pytest.approx(5.0)


def test_rsi_monotone_up_is_high():
    n = 60
    close = pd.Series(100.0 * 1.01 ** np.arange(n), index=_idx(n))
    rsi = indicators.rsi_wilder(close, 9)
    assert rsi.iloc[-1] > 95.0


def test_rsi_alternating_near_50():
    n = 60
    path = np.array([1.01 if i % 2 == 0 else 1 / 1.01 for i in range(n)]).cumprod() * 100.0
    rsi = indicators.rsi_wilder(pd.Series(path, index=_idx(n)), 9)
    assert 45.0 < rsi.iloc[-1] < 55.0


def test_macd_hist_flip_equals_signal_cross():
    n = 120
    rng = np.random.default_rng(7)
    close = pd.Series(100.0 + np.cumsum(rng.normal(0, 1.5, n)), index=_idx(n))
    line, sig, hist = indicators.macd(close, 12, 26, 9)
    # independent definition: hist > 0 <=> line > signal
    assert (hist > 0).equals(line > sig)


def test_bollinger_known_window():
    # closes 1..20: mid = 10.5, population sd = sqrt(399/12)
    close = pd.Series(np.arange(1.0, 41.0), index=_idx(40))
    mid, upper, lower, pct_b, bw = indicators.bollinger(close, 20, 2.0)
    window = np.arange(1.0, 21.0)
    sd = np.std(window, ddof=0)  # independent computation
    assert mid.iloc[19] == pytest.approx(10.5)
    assert upper.iloc[19] == pytest.approx(10.5 + 2.0 * sd)
    assert lower.iloc[19] == pytest.approx(10.5 - 2.0 * sd)
    # %B at day 20 (close = 20)
    assert pct_b.iloc[19] == pytest.approx((20.0 - (10.5 - 2.0 * sd)) / (4.0 * sd))
    assert bw.iloc[19] == pytest.approx(4.0 * sd / 10.5)


def test_squeeze_on_definition():
    bw = pd.Series([5.0, 5.0, 5.0, 3.0, 4.0, 4.0, 2.0, 5.0, 5.0], index=_idx(9))
    sq = indicators.squeeze_on(bw, n=4)
    # prior_min = shift(1).rolling(4, min_periods=4).min()
    # pos 3: window only has 3 values -> NaN -> False
    assert not sq.iloc[3]
    # pos 4: prior window [5,5,5,3], min=3, bw=4 -> 4 <= 3 is False
    assert not sq.iloc[4]
    assert not sq.iloc[5]  # bw 4 > prior min 3
    assert sq.iloc[6]       # bw 2 <= prior min 3
    assert not sq.iloc[7]   # bw 5 > prior min 2
    assert not sq.iloc[8]


def test_ma_cross_no_lookahead():
    n = 200
    rng = np.random.default_rng(11)
    close = pd.Series(100.0 + np.cumsum(rng.normal(0, 1.0, n)), index=_idx(n))
    trig_l, trig_s = baselines.ma_cross_triggers(close, 20, 50)
    k = 100
    mutated = close.copy()
    mutated.iloc[k + 1 :] = mutated.iloc[k + 1 :] * 3.0 + 50.0
    tl2, ts2 = baselines.ma_cross_triggers(mutated, 20, 50)
    pd.testing.assert_series_equal(trig_l.iloc[: k + 1], tl2.iloc[: k + 1])
    pd.testing.assert_series_equal(trig_s.iloc[: k + 1], ts2.iloc[: k + 1])


def test_ma_cross_no_warmup_triggers():
    n = 60
    close = pd.Series(100.0 * 1.01 ** np.arange(n), index=_idx(n))
    trig_l, _ = baselines.ma_cross_triggers(close, 20, 50)
    assert not trig_l.iloc[:50].any()  # MA50 invalid before day 50
