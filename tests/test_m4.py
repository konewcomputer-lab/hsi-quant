"""M4 tests: spec lock, engine exit rules (hand-calced), folds, DSR."""

import numpy as np
import pandas as pd
import pytest

from backtest.engine import run_baseline, run_strategy
from research.spec import load_named, verify_named_lock
from research.walk_forward import FOLD_YEARS, dsr_probability, fold_windows

COST = 0.001


def _toy(n_days=40, growth=0.01):
    idx = pd.date_range("2024-01-01", periods=n_days, freq="D")
    opens, closes = [100.0], [100.0 * (1 + growth)]
    for _ in range(n_days - 1):
        o = closes[-1]
        opens.append(o)
        closes.append(o * (1 + growth))
    return idx, pd.Series(opens, index=idx), pd.Series(closes, index=idx)


def _trig(idx, positions, direction="long"):
    s = pd.Series(False, index=idx)
    for p in positions:
        s.iloc[p] = True
    other = pd.Series(False, index=idx)
    return (s, other) if direction == "long" else (other, s)


def test_m4_spec_locked():
    spec = load_named("m4")
    assert spec["version"] == "1.1.0"
    assert spec["walk_forward"]["val_years"] == "1995..2019"
    assert int(spec["walk_forward"]["purge_days"]) == 250
    assert spec["protections"]["no_iteration_on_test"] is True
    # v1.1 only pre-registers the future DSR convention; this round's gate is frozen
    assert "future_revisions_v1_1" in spec
    assert spec["future_revisions_v1_1"]["dsr_sigma_source_next_round"] == "per_bucket_pool"
    assert "no post-hoc gate relaxation" in spec["future_revisions_v1_1"]["forbidden_now"]
    assert verify_named_lock("m4") == []


def test_run_strategy_fixed_matches_run_baseline():
    idx, opens, closes = _toy()
    tl, ts = _trig(idx, [10])
    a = run_baseline(
        tl, ts, long_flat=True, horizon=5, exec_open=False,
        long_open=opens, long_close=closes, ref_open=opens, ref_close=closes,
    )
    b = run_strategy(
        tl, ts, long_flat=True, exit_rule="fixed", horizon=5, exec_open=False,
        long_open=opens, long_close=closes, ref_open=opens, ref_close=closes,
    )
    assert b["n_trades"] == a["n_trades"] == 1
    b_total = float(np.prod(b["factors"]) - 1.0)
    assert b_total == pytest.approx(a["total_return"], abs=5e-7)  # metrics rounded to 6dp


def test_opposite_exit_hand_calc():
    idx, opens, closes = _toy()
    tl, ts = _trig(idx, [10])
    exit_trig = pd.Series(False, index=idx)
    exit_trig.iloc[20] = True
    r = run_strategy(
        tl, ts, long_flat=True, exit_rule="opposite", horizon=None, exec_open=False,
        long_open=opens, long_close=closes, ref_open=opens, ref_close=closes,
        exit_trig=exit_trig, cap_days=30,
    )
    assert r["n_trades"] == 1
    tr = r["trades"][0]
    assert tr["reason"] == "opposite"
    assert tr["entry_pos"] == 11
    assert tr["exit_pos"] == 21  # trigger at close 20 -> exit t+1
    expected = (1 - COST) * 1.01**10 * (1 - COST)
    assert tr["ret"] == pytest.approx(expected - 1.0, abs=5e-7)


def test_atr_trail_hand_calc():
    # 41 days: rise for 38, -6% crash at pos 38, two filler days after
    idx = pd.date_range("2024-01-01", periods=41, freq="D")
    base = 100.0 * 1.01 ** np.arange(38.0)
    crash = base[-1] * 0.94
    closes = pd.Series(
        np.concatenate([base, [crash, crash * 1.01, crash * 1.01**2]]), index=idx
    )
    opens = closes.shift(1).fillna(closes.iloc[0])
    atr_pct = pd.Series(0.01, index=idx)  # constant 1% -> k=2 threshold 2%
    tl, ts = _trig(idx, [10])
    r = run_strategy(
        tl, ts, long_flat=True, exit_rule="atr_trail", horizon=None, exec_open=False,
        long_open=opens, long_close=closes, ref_open=opens, ref_close=closes,
        atr_pct=atr_pct, trail_k=2.0, cap_days=40,
    )
    assert r["n_trades"] == 1
    tr = r["trades"][0]
    assert tr["reason"] == "trail"
    assert tr["exit_pos"] == 39  # crash close at pos 38 -> exit t+1


def test_cap_exit_when_no_trigger():
    idx, opens, closes = _toy()
    tl, ts = _trig(idx, [10])
    r = run_strategy(
        tl, ts, long_flat=True, exit_rule="opposite", horizon=None, exec_open=False,
        long_open=opens, long_close=closes, ref_open=opens, ref_close=closes,
        exit_trig=pd.Series(False, index=idx), cap_days=10,
    )
    tr = r["trades"][0]
    assert tr["reason"] == "cap"
    assert tr["exit_pos"] == 21  # entry 11 + cap 10
    assert tr["truncated"] is False


def test_window_end_truncation_marks_trade():
    idx, opens, closes = _toy(n_days=14)
    tl, ts = _trig(idx, [10])
    r = run_strategy(
        tl, ts, long_flat=True, exit_rule="fixed", horizon=5, exec_open=False,
        long_open=opens, long_close=closes, ref_open=opens, ref_close=closes,
    )
    tr = r["trades"][0]
    assert tr["reason"] == "window_end"
    assert tr["truncated"] is True
    assert tr["exit_pos"] == 13


def test_blended_long_leg_open_close_same_scale_real():
    from data import cache as data_cache
    from research.walk_forward import build_blended_long_leg

    hsi = data_cache.load_cache("hsi_yf")
    tr = data_cache.load_cache("tr2800_yf")
    long_close, long_open = build_blended_long_leg(hsi["close"], hsi["open"], tr)
    ratio = (long_open / long_close - 1.0).abs()
    # regression: pre-fix this hit ~60% on 2008+ days (raw open vs adjusted close)
    assert float(ratio.max()) < 0.30
    assert float(ratio.median()) < 0.02


def test_blended_long_leg_preserves_intraday_ratio_on_synthetic():
    from research.walk_forward import build_blended_long_leg

    idx = pd.date_range("2024-01-01", periods=5, freq="D")
    close = pd.Series([100.0, 101.0, 102.0, 103.0, 104.0], index=idx)
    hsi_open = close * 0.995
    tr = pd.DataFrame(
        {
            "open": [10.0, 10.1, 10.2, 10.3, 10.4],
            "close": [10.5, 10.6, 10.7, 10.8, 10.9],
            "adj_close": [9.0, 9.1, 9.2, 9.3, 9.4],  # adj factor = 6/7
        },
        index=idx,
    )
    long_close, long_open = build_blended_long_leg(close, hsi_open, tr)
    expected = tr["open"] / tr["close"]  # intraday ratio preserved on adj scale
    pd.testing.assert_series_equal(long_open / long_close, expected)


def test_blended_carries_flat_on_etf_missing_days():
    from research.walk_forward import build_blended_long_leg

    idx = pd.date_range("2024-01-01", periods=6, freq="D")
    close = pd.Series([100.0, 101.0, 102.0, 103.0, 104.0, 105.0], index=idx)
    hsi_open = close * 0.995
    tr_idx = idx[[0, 1, 2, 4, 5]]  # day 3: ^HSI bar exists, ETF bar missing
    tr = pd.DataFrame(
        {
            "open": [10.0, 10.2, 10.4, 10.8, 11.0],
            "close": [10.5, 10.7, 10.9, 11.3, 11.5],
            "adj_close": [9.0, 9.2, 9.4, 9.8, 10.0],
        },
        index=tr_idx,
    )
    long_close, long_open = build_blended_long_leg(close, hsi_open, tr)
    # ETF-missing day carries the previous ETF value FLAT (never index scale)
    assert long_close.iloc[3] == pytest.approx(long_close.iloc[2])
    assert long_open.iloc[3] == pytest.approx(long_open.iloc[2])
    # regression for the voided final-eval run #1: no x1000/x0.001 whipsaws
    assert float(long_close.pct_change().abs().max()) < 0.10


def test_fold_windows_all_before_test():
    idx = pd.date_range("1990-01-01", "2019-12-31", freq="D")
    folds = fold_windows(idx)
    assert [y for y, _, _ in folds] == FOLD_YEARS
    assert FOLD_YEARS[0] == 1995 and FOLD_YEARS[-1] == 2019
    for _y, lo, hi in folds:
        assert 250 <= hi - lo <= 366


def test_dsr_probability_structural():
    p_hi = dsr_probability(1.5, 6000, sigma_d=0.005, n_trials=2000)
    p_lo = dsr_probability(0.2, 6000, sigma_d=0.005, n_trials=2000)
    assert p_hi is not None and p_lo is not None
    assert 0.0 <= p_lo <= p_hi <= 1.0
    assert dsr_probability(1.5, 6000, sigma_d=0.0, n_trials=2000) is None
    assert dsr_probability(1.5, 6000, sigma_d=0.005, n_trials=1) is None
