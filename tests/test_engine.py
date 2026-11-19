"""Engine unit tests: hand-calculated toy scenarios (plan §5: toy checks are mandatory)."""

import pandas as pd
import pytest

from backtest.engine import run_baseline

FEE_D = 0.0125 / 252.0
COST = 0.001


def _toy(n_days=40, growth=0.01):
    """Gapless series: open(t) = close(t-1), close(t) = open(t) * (1 + growth)."""
    idx = pd.date_range("2024-01-01", periods=n_days, freq="D")
    opens, closes = [100.0], [100.0 * (1.0 + growth)]
    for _ in range(n_days - 1):
        o = closes[-1]
        opens.append(o)
        closes.append(o * (1.0 + growth))
    return pd.Series(opens, index=idx), pd.Series(closes, index=idx)


def _one_trigger(idx, pos, direction="long"):
    t = pd.Series(False, index=idx)
    t.iloc[pos] = True
    if direction == "long":
        return t, pd.Series(False, index=idx)
    return pd.Series(False, index=idx), t


def test_close_mode_long_hand_calc():
    opens, closes = _toy()
    trig_l, trig_s = _one_trigger(closes.index, 10)
    res = run_baseline(
        trig_l, trig_s, long_flat=True, horizon=5, exec_open=False,
        long_open=opens, long_close=closes, ref_open=opens, ref_close=closes,
    )
    # entry day 11: cost only; days 12..16: 1.01 each, day 16 also cost
    expected = (1.0 - COST) * 1.01**5 * (1.0 - COST)
    assert res["n_trades"] == 1
    # perf_metrics reports rounded to 6dp -> abs tolerance 5e-7
    assert res["total_return"] == pytest.approx(expected - 1.0, abs=5e-7)
    assert res["n_truncated"] == 0
    assert res["exposure"] == pytest.approx(6 / 40)
    assert res["avg_hold_days"] == pytest.approx(6.0)


def test_open_mode_short_hand_calc():
    opens, closes = _toy()
    trig_l = pd.Series(False, index=closes.index)
    _, trig_s = _one_trigger(closes.index, 10, direction="short")
    res = run_baseline(
        trig_l, trig_s, long_flat=False, horizon=5, exec_open=True,
        long_open=opens, long_close=closes, ref_open=opens, ref_close=closes,
    )
    # day e: 1-(0.01)-fee, cost; days e+1..e+4: 1-0.01-fee; day x: gapless open exit
    # (ratio 1.0): 1-fee, cost
    expected = (1.0 - 0.01 - FEE_D) * (1.0 - COST)
    expected *= (1.0 - 0.01 - FEE_D) ** 4
    expected *= (1.0 - FEE_D) * (1.0 - COST)
    assert res["n_trades"] == 1
    assert res["n_short"] == 1
    assert res["total_return"] == pytest.approx(expected - 1.0, abs=5e-7)


def test_close_mode_short_no_fee_on_entry_day():
    opens, closes = _toy()
    _, trig_s = _one_trigger(closes.index, 10, direction="short")
    res = run_baseline(
        pd.Series(False, index=closes.index), trig_s, long_flat=False,
        horizon=5, exec_open=False,
        long_open=opens, long_close=closes, ref_open=opens, ref_close=closes,
    )
    # day e: cost only (no price, no fee); days e+1..e+5: -(0.01)-fee; day e+5 also cost
    expected = (1.0 - COST)
    expected *= (1.0 - 0.01 - FEE_D) ** 5
    expected *= (1.0 - COST)
    assert res["total_return"] == pytest.approx(expected - 1.0, abs=5e-7)


def test_truncated_trade_flagged():
    opens, closes = _toy(n_days=14)
    trig_l, trig_s = _one_trigger(closes.index, 10)
    res = run_baseline(
        trig_l, trig_s, long_flat=True, horizon=5, exec_open=False,
        long_open=opens, long_close=closes, ref_open=opens, ref_close=closes,
    )
    assert res["n_trades"] == 1
    assert res["n_truncated"] == 1
    assert res["avg_hold_days"] == pytest.approx(3.0)  # days 11..13


def test_in_position_skips_triggers():
    opens, closes = _toy()
    trig_l, _ = _one_trigger(closes.index, 10)
    trig_l.iloc[12] = True  # fires while position open -> must be ignored
    trig_l.iloc[17] = True  # after exit (x=16) -> second trade
    res = run_baseline(
        trig_l, pd.Series(False, index=closes.index), long_flat=True, horizon=5,
        exec_open=False, long_open=opens, long_close=closes, ref_open=opens,
        ref_close=closes,
    )
    assert res["n_trades"] == 2


def test_long_flat_ignores_short_triggers():
    opens, closes = _toy()
    _, trig_s = _one_trigger(closes.index, 10, direction="short")
    res = run_baseline(
        pd.Series(False, index=closes.index), trig_s, long_flat=True, horizon=5,
        exec_open=False, long_open=opens, long_close=closes, ref_open=opens,
        ref_close=closes,
    )
    assert res["n_trades"] == 0
    assert res["total_return"] == pytest.approx(0.0)
    assert res["sharpe"] is None
