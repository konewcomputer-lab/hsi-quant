"""M3 spec lock + engine unit tests."""

import numpy as np
import pandas as pd
import pytest

from research import event_study
from research.spec import load_spec, verify_lock


def test_m3_spec_locked():
    spec = load_spec()
    assert spec["version"] == "1.0.0"
    assert spec["horizons"] == [3, 5, 10, 20, 60, 120, 250]
    assert verify_lock() == []


def test_benjamini_hochberg_known_values():
    q = event_study.benjamini_hochberg(np.array([0.01, 0.02, 0.5]))
    assert q[0] == pytest.approx(0.03)
    assert q[1] == pytest.approx(0.03)
    assert q[2] == pytest.approx(0.5)
    q2 = event_study.benjamini_hochberg(np.array([0.001, np.nan, 0.02, 0.8]))
    assert np.isnan(q2[1])
    # NaN excluded -> family m=3: q(0.001)=0.003, q(0.02)=0.03, q(0.8)=0.8
    assert q2[0] == pytest.approx(0.003)
    assert q2[2] == pytest.approx(0.03)
    assert q2[3] == pytest.approx(0.8)


def _idx(n):
    return pd.date_range("2000-01-03", periods=n, freq="D")


def test_forward_returns_known():
    close = pd.Series([100.0, 110.0, 121.0, 133.1], index=_idx(4))
    fwd = event_study.forward_returns(close, 1)
    assert fwd.iloc[0] == pytest.approx(0.10)
    assert fwd.iloc[2] == pytest.approx(0.10)
    assert pd.isna(fwd.iloc[3])
    fwd2 = event_study.forward_returns(close, 2)
    assert fwd2.iloc[0] == pytest.approx(0.21)


def test_flag_window_mask():
    idx = _idx(30)
    m = event_study.flag_window_mask(idx, 5, [idx[10]])
    assert list(np.nonzero(m)[0]) == [5, 6, 7, 8, 9, 10]
    m2 = event_study.flag_window_mask(idx, 3, [])
    assert not m2.any()


def test_gated_close_replaces_and_logs(tmp_path):
    idx = _idx(3)
    a = pd.Series([100.0, 101.0, 102.9], index=idx)
    b = pd.Series([100.0, 101.0, 102.0], index=idx)
    log = tmp_path / "gate-log.jsonl"
    close, rows = event_study.gated_close(a, b, gate_bp=50.0, log_path=log)
    assert len(rows) == 1
    assert close.iloc[2] == pytest.approx(102.0)
    assert rows[0]["action"] == "use_secondary_close"
    assert log.exists()


def _edge_toy(n=300, cond_positions=None, h=5, boost=0.01):
    """Returns are zero except +boost on the h days after each condition day."""
    ret = np.zeros(n)
    for t in cond_positions:
        ret[t + 1 : t + 1 + h] = boost
    close = pd.Series(100.0 * np.cumprod(1.0 + ret), index=_idx(n))
    cond = pd.Series(False, index=close.index)
    for t in cond_positions:
        cond.iloc[t] = True
    return close, cond


def test_nw_edge_detects_injected_edge():
    positions = list(range(50, 300, 20))   # 13 events -> clears the n>=10 guard
    close, cond = _edge_toy(cond_positions=positions)
    st = event_study.nw_edge(close, cond, 5)
    assert st["insufficient"] is False
    # mean_cond = 1.01^5-1 = 5.10%; windows adjacent to events also carry boosts,
    # so the edge vs the unconditional mean lands just under 4%:
    assert st["edge"] > 0.03
    assert st["t_stat"] > 5.0
    assert st["p_value"] < 1e-5


def test_nw_edge_null_condition_flat():
    rng = np.random.default_rng(11)
    close = pd.Series(100.0 * np.cumprod(1.0 + rng.normal(0, 0.01, 400)), index=_idx(400))
    cond = pd.Series(rng.random(400) < 0.5, index=close.index)
    st = event_study.nw_edge(close, cond, 5)
    assert abs(st["t_stat"]) < 3.0  # seeded null; descriptive sanity only


def test_nonoverlap_greedy_and_grid():
    positions = [60, 200, 400]
    close, cond = _edge_toy(n=600, cond_positions=positions, h=60, boost=0.002)
    st = event_study.nonoverlap_edge(close, cond, 60)
    assert st["eff_n"] == 3          # all spaced >= h
    assert st["n_grid"] > 5
    assert st["edge"] > 0
    assert st["p_value"] < 0.05


def test_nonoverlap_close_events_skipped():
    positions = [50, 80, 400]
    close, cond = _edge_toy(n=600, cond_positions=positions, h=100, boost=0.001)
    st = event_study.nonoverlap_edge(close, cond, 100)
    # 80 is within [50, 50+100) -> skipped; 400 taken
    assert st["eff_n"] == 2


def test_era_bounds_and_spec_subperiods():
    idx = pd.date_range("1990-01-01", periods=4000, freq="D")
    eras = event_study.era_bounds(idx, load_spec()["subperiods"])
    assert [e[0] for e in eras] == ["era1", "era2", "era3", "era4"]
    lo1, hi1 = eras[0][1], eras[0][2]
    assert idx[lo1].year == 1990
    assert idx[hi1 - 1].year == 1996
