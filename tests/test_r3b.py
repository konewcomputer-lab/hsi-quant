"""R3b tests: no-lookahead battery for the 9 v3 conditions + causal alignment."""

import numpy as np
import pandas as pd
import pytest

from features.cross_conditions import align_series, build_any
from features.registry import load_registry


def _idx(n):
    return pd.date_range("2000-01-03", periods=n, freq="D")


@pytest.fixture(scope="module")
def frames():
    n = 700
    idx = _idx(n)
    rng = np.random.default_rng(21)
    ret = np.concatenate([
        rng.normal(0.0, 0.004, 200),
        rng.choice([-0.02, 0.02], 100),
        rng.normal(0.0, 0.001, 20),
        rng.normal(0.02, 0.005, 180),        # hsce rallies late
        rng.normal(0.0, 0.005, 200),
    ])
    close = pd.Series(100.0 * np.cumprod(1.0 + ret), index=idx)
    open_ = close * (1.0 + rng.normal(0.0, 0.002, n))
    high = pd.concat([close, open_], axis=1).max(axis=1) * 1.001
    low = pd.concat([close, open_], axis=1).min(axis=1) * 0.999
    ext_idx = _idx(n + 10)                    # external has its own calendar
    gspc = pd.Series(100.0 * np.cumprod(1 + rng.normal(0.0, 0.01, n + 10)), index=ext_idx)
    vix = pd.Series(20.0 + rng.normal(0.0, 2.0, n + 10).cumsum() * 0.05, index=ext_idx)
    tnx = pd.Series(4.0 + rng.normal(0.0, 0.03, n + 10).cumsum() * 0.01, index=ext_idx)
    dxy = pd.Series(100.0 + rng.normal(0.0, 0.3, n + 10).cumsum() * 0.05, index=ext_idx)
    n225 = pd.Series(100.0 * np.cumprod(1 + rng.normal(0.0, 0.01, n + 10)), index=ext_idx)
    hsce = pd.Series(100.0 * np.cumprod(1 + np.concatenate([
        rng.normal(0.0, 0.005, 400), rng.normal(0.008, 0.006, 300)])), index=idx)
    f = {
        "hsi_close": close, "hsi_open": open_, "hsi_high": high, "hsi_low": low,
        "r3_gspc_yf": align_series(gspc, idx, shift=True),
        "r3_vix_yf": align_series(vix, idx, shift=True),
        "r3_tnx_yf": align_series(tnx, idx, shift=True),
        "r3_dxy_yf": align_series(dxy, idx, shift=True),
        "r3_n225_yf": align_series(n225, idx, shift=True),
        "r3_hsce_yf": align_series(hsce, idx, shift=False),
    }
    f["_raw"] = {"gspc": gspc, "vix": vix, "tnx": tnx, "dxy": dxy, "n225": n225}
    return f


def _v3_entries():
    reg = load_registry()
    return [dict(e, tier=t) for t in ("primary", "secondary") for e in reg[t]
            if e["kind"].startswith(("hsi_gap", "ext_"))]


def test_all_v3_conditions_bool_no_nan_warmup(frames):
    for e in _v3_entries():
        out = build_any(e, frames)
        assert out.dtype == bool, e["id"]
        assert not out.isna().any(), e["id"]
        assert not out.iloc[: e["warmup_days"]].any(), f"warmup leak: {e['id']}"
        assert len(out) == len(frames["hsi_close"])


def test_no_lookahead_future_mutation(frames):
    k = 350
    f2 = dict(frames)
    c2 = frames["hsi_close"].copy()
    c2.iloc[k + 1:] *= 3.0
    f2["hsi_close"] = c2
    for e in _v3_entries():
        a = build_any(e, frames)
        b = build_any(e, f2)
        pd.testing.assert_series_equal(a.iloc[: k + 1], b.iloc[: k + 1])


def test_no_lookahead_future_shuffle(frames):
    k = 350
    rng = np.random.default_rng(5)
    perm = rng.permutation(len(frames["hsi_close"]) - k - 1) + k + 1
    f2 = dict(frames)
    c2 = frames["hsi_close"].copy()
    c2.iloc[k + 1:] = frames["hsi_close"].iloc[perm].to_numpy()
    f2["hsi_close"] = c2
    for e in _v3_entries():
        a = build_any(e, frames)
        b = build_any(e, f2)
        pd.testing.assert_series_equal(a.iloc[: k + 1], b.iloc[: k + 1])


def test_shift1_alignment_is_causal():
    """A gspc jump dated k must reach HSI-day conditions at k+1, never at k."""
    n = 30
    idx = _idx(n)
    gspc = pd.Series(100.0, index=_idx(n + 5))
    gspc.iloc[15] = 110.0  # +10% jump on external day 15
    aligned = align_series(gspc, idx, shift=True)
    assert aligned.iloc[15] == 100.0   # HSI day 15 still reads day-14 value
    assert aligned.iloc[16] == 110.0   # day 16 reads the jump (t-1)
    ret = aligned.pct_change()
    assert ret.iloc[15] == 0.0
    assert ret.iloc[16] == pytest.approx(0.10)


def test_gap_reclaim_known_answer():
    idx = _idx(6)
    # day3: prev close 100, open 98 (-2% gap), close 98.9 > open -> reclaim
    # day4: open 98 again, close 97.9 < open -> failed reclaim
    close = pd.Series([100.0, 100.2, 100.0, 98.9, 97.9, 98.0], index=idx)
    open_ = pd.Series([99.5, 100.1, 99.8, 98.0, 98.0, 98.0], index=idx)
    frames = {"hsi_close": close, "hsi_open": open_,
              "hsi_high": close * 1.01, "hsi_low": close * 0.99}
    reg = load_registry()
    e = next(x for x in reg["primary"] if x["id"] == "gap_down_reclaim_long")
    out = build_any(e, frames)
    assert bool(out.iloc[3]) is True    # gapped down 2%, closed above open
    assert bool(out.iloc[4]) is False   # gapped down but closed below open


def test_relstr_detects_hsce_outperformance(frames):
    reg = load_registry()
    e = next(x for x in reg["secondary"] if x["id"] == "hsce_hsi_relstr_state_up")
    out = build_any(e, frames)
    late = out.iloc[450:650]
    assert late.mean() > 0.5            # hsce rallies vs hsi late in the fixture
