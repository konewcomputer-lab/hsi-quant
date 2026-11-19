"""Condition-library tests: no-lookahead battery, warm-up, known answers (plan §3)."""

import numpy as np
import pandas as pd
import pytest

from features.conditions import build_condition
from features.cross_conditions import align_series, build_any
from features.registry import load_registry


def _idx(n):
    return pd.date_range("2000-01-03", periods=n, freq="D")


@pytest.fixture(scope="module")
def synthetic_ohlc():
    """700-day frame with calm -> wild -> squeeze+jump -> trend regimes (seed fixed)."""
    rng = np.random.default_rng(42)
    n = 700
    ret = np.zeros(n)
    ret[:200] = rng.normal(0.0, 0.004, 200)            # calm
    ret[200:330] = rng.choice([-0.03, 0.03], 130)      # wild swings (long enough to
    ret[330:350] = rng.normal(0.0, 0.001, 20)          # survive the 420d vol warmup)
    ret[350] = 0.05                                    # breakout jump
    ret[351:460] = rng.choice([-0.025, 0.025], 109)     # wild again, runs past 420
    ret[460:] = 0.01 + rng.normal(0.0, 0.005, 240)     # strong trend
    close = pd.Series(100.0 * np.cumprod(1.0 + ret), index=_idx(n))
    u = pd.Series(np.abs(rng.normal(0.004, 0.002, n)) + 0.001, index=_idx(n))
    high = close * (1.0 + u)
    low = close * (1.0 - u)
    return close, high, low


@pytest.fixture(scope="module")
def entries():
    data = load_registry()
    return [dict(e, tier=t) for t in ("primary", "secondary") for e in data[t]]


@pytest.fixture(scope="module")
def frames(synthetic_ohlc):
    """Synthetic multi-source frames covering both v2 and v3 kinds."""
    close, high, low = synthetic_ohlc
    rng = np.random.default_rng(99)
    open_ = close * (1.0 + rng.normal(0.0, 0.002, len(close)))
    f = {
        "hsi_close": close, "hsi_open": open_, "hsi_high": high, "hsi_low": low,
    }
    ext_rng = np.random.default_rng(123)
    for name in ("r3_gspc_yf", "r3_vix_yf", "r3_tnx_yf", "r3_dxy_yf", "r3_n225_yf"):
        ext = pd.Series(100.0 * np.cumprod(1 + ext_rng.normal(0, 0.01, len(close))),
                        index=close.index)
        f[name] = align_series(ext, close.index, shift=True)
    hsce = pd.Series(100.0 * np.cumprod(1 + ext_rng.normal(0.001, 0.008, len(close))),
                     index=close.index)
    f["r3_hsce_yf"] = align_series(hsce, close.index, shift=False)
    return f


def _build(entry, f):
    return build_any(entry, f)


def test_all_conditions_buildable_bool_no_nan(synthetic_ohlc, entries, frames):
    for e in entries:
        out = _build(e, frames)
        assert out.dtype == bool, e["id"]
        assert not out.isna().any(), e["id"]


def test_warmup_respected(synthetic_ohlc, entries, frames):
    close, _high, _low = synthetic_ohlc
    for e in entries:
        out = _build(e, frames)
        assert not out.iloc[: e["warmup_days"]].any(), f"warmup leak: {e['id']}"
        assert len(out) == len(close)


def test_no_lookahead_future_mutation(synthetic_ohlc, entries, frames):
    """plan §3: mutating FUTURE data must leave all past condition values unchanged."""
    close, high, low = synthetic_ohlc
    k = 350
    f2 = dict(frames)
    c2 = close.copy()
    h2 = high.copy()
    l2 = low.copy()
    c2.iloc[k + 1 :] = c2.iloc[k + 1 :] * 3.0 + 50.0
    h2.iloc[k + 1 :] = h2.iloc[k + 1 :] * 2.5 + 20.0
    l2.iloc[k + 1 :] = l2.iloc[k + 1 :] * 2.5 - 10.0
    f2["hsi_close"], f2["hsi_high"], f2["hsi_low"] = c2, h2, l2
    for e in entries:
        a = _build(e, frames)
        b = _build(e, f2)
        pd.testing.assert_series_equal(a.iloc[: k + 1], b.iloc[: k + 1])


def test_no_lookahead_future_shuffle(synthetic_ohlc, entries, frames):
    """plan §3 wording: shuffle the future block -> past signals must not move."""
    close, _high, _low = synthetic_ohlc
    k = 350
    rng = np.random.default_rng(7)
    perm = rng.permutation(len(close) - k - 1) + k + 1
    f2 = dict(frames)
    c2 = close.copy()
    c2.iloc[k + 1 :] = close.iloc[perm].to_numpy()
    f2["hsi_close"] = c2
    for e in entries:
        a = _build(e, frames)
        b = _build(e, f2)
        pd.testing.assert_series_equal(a.iloc[: k + 1], b.iloc[: k + 1])


def _run(entry_id, close, high=None, low=None):
    data = load_registry()
    e = next(x for t in ("primary", "secondary") for x in data[t] if x["id"] == entry_id)
    return build_condition(e, close, high, low)


def test_donchian_break_up_strict_rise():
    close = pd.Series(np.arange(1.0, 41.0), index=_idx(40))
    out = _run("donchian20_break_up", close)
    assert not out.iloc[:21].any()
    assert out.iloc[21:].all()


def test_price_above_ma200_and_slope_on_trend():
    close = pd.Series(100.0 * 1.01 ** np.arange(700.0), index=_idx(700))
    above = _run("price_above_ma200", close)
    slope = _run("ma200_slope_up", close)
    assert above.iloc[210:].all()
    assert slope.iloc[230:].all()
    falling = close[::-1].reset_index(drop=True)
    falling.index = close.index
    below = _run("price_below_ma200", falling)
    assert below.iloc[210:].all()


def test_stoch_wr_oversold_on_decline():
    n = 60
    close = pd.Series(100.0 * 0.99 ** np.arange(float(n)), index=_idx(n))
    high = close * 1.001
    low = close * 0.999
    stoch = _run("stoch14_state_oversold", close, high, low)
    wr = _run("wr14_state_oversold", close, high, low)
    assert stoch.iloc[17:].all()
    assert wr.iloc[15:].all()


def test_cci_adx_strong_uptrend():
    n = 300
    close = pd.Series(100.0 * 1.02 ** np.arange(float(n)), index=_idx(n))
    rng = np.random.default_rng(3)
    u = np.abs(rng.normal(0.003, 0.001, n)) + 0.001
    high = close * (1.0 + u)
    low = close * (1.0 - u)
    cci = _run("cci20_state_above_plus100", close, high, low)
    adx = _run("adx14_state_above_25", close, high, low)
    assert cci.iloc[25:].mean() > 0.5
    assert adx.iloc[60:].mean() > 0.9


def test_regime_percentiles_expand_after_vol_shift(synthetic_ohlc):
    close, high, low = synthetic_ohlc
    atr_hi = _run("atr14pct_expanding_above_80", close, high, low)
    vol_hi = _run("vol200d_pct_expanding_above_80", close, high, low)
    # after the wild regime starts, high-vol percentile flags must fire
    assert atr_hi.iloc[230:280].any()
    assert vol_hi.iloc[420:500].any()
    # expanding-only: percentile ranks are causal (covered by mutation test too)
    assert not atr_hi.iloc[:230].any()


def test_rsi_state_below_on_crash_run():
    close = pd.Series(100.0 * 0.97 ** np.arange(float(40)), index=_idx(40))
    out = _run("rsi9_state_below_30", close)
    assert out.iloc[12:].all()


def test_bb_meanrev_and_squeeze_fire(synthetic_ohlc):
    close, high, low = synthetic_ohlc
    mrev = _run("bb_meanrev_long", close, high, low)
    squeeze = _run("bb_squeeze_long", close, high, low)
    assert mrev.any()          # wild swings must pierce the lower band at least once
    assert squeeze.any()      # the 300..320 squeeze + 320 jump must be caught


def test_volume_family_excluded():
    data = load_registry()
    assert "volume" in data["rules"]["excluded_families"]
    for t in ("primary", "secondary"):
        assert all(e["family"] != "volume" for e in data[t])
