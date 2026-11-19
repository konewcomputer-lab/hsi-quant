"""Short-leg synthesizer: hand-calculated decay checks (plan-v1.1 §9).

Pre-registered convention: r_short(t) = -r_index(t) - annual_fee/252,
NAV(t) = NAV(t-1) * (1 + r_short(t)), NAV(first date) = 1.0.
"""

import pandas as pd
import pytest

from data.short_leg import synth_inverse_nav


def _closes(values: list[float]) -> pd.Series:
    idx = pd.date_range("2024-01-01", periods=len(values), freq="D")
    return pd.Series(values, index=idx, dtype="float64")


def test_first_day_nav_is_one():
    nav = synth_inverse_nav(_closes([100.0, 101.0, 102.0]))
    assert nav.iloc[0] == pytest.approx(1.0)


def test_zero_fee_asymmetric_path_hand_calc():
    # index: +10%, -20%, +10% -> 100 -> 110 -> 88 -> 96.8 (cum -3.2%)
    nav = synth_inverse_nav(_closes([100.0, 110.0, 88.0, 96.8]), annual_fee=0.0)
    # hand: day1 = 1*(1-0.10) = 0.90; day2 = 0.90*1.20 = 1.08; day3 = 1.08*0.90 = 0.972
    assert nav.iloc[1] == pytest.approx(0.9)
    assert nav.iloc[2] == pytest.approx(1.08)
    assert nav.iloc[3] == pytest.approx(0.972)
    # volatility decay: a naive static short would have made +3.2% (1.032);
    # the daily-reset product LOST 2.8% on the same round trip.
    assert 96.8 / 100.0 - 1 == pytest.approx(-0.032)
    assert nav.iloc[3] < 1.032


def test_flat_index_still_loses_after_round_trip():
    # +25% then -20%: index flat (100 -> 125 -> 100); daily-reset inverse loses 10%.
    nav = synth_inverse_nav(_closes([100.0, 125.0, 100.0]), annual_fee=0.0)
    assert nav.iloc[1] == pytest.approx(0.75)
    assert nav.iloc[2] == pytest.approx(0.90)
    assert nav.iloc[2] < 1.0  # decay on a flat index - plan §9: finding, not bug


def test_fee_accrual_hand_calc():
    # closes: 100 -> 110 (+10%) -> 88 (-20%); explicit fee 1.25% -> f = 0.0125/252
    # (fee VALUE is arbitrary for this math test; the v1.2 default is 2.5%, see below)
    nav = synth_inverse_nav(_closes([100.0, 110.0, 88.0]), annual_fee=0.0125)
    # hand (independently written decimals):
    #   f = 0.0125/252 = 0.00004960317460317...
    #   day1 = 1 - 0.10 - f = 0.8999503968253968
    #   day2 = day1 * (1 + 0.20 - f) = 0.8999503968253968 * 1.1999503968253968
    expected_day1 = 0.8999503968253968
    expected_day2 = expected_day1 * 1.1999503968253968
    assert nav.iloc[1] == pytest.approx(expected_day1, rel=1e-12)
    assert nav.iloc[2] == pytest.approx(expected_day2, rel=1e-12)
    # fee strictly reduces the path vs the zero-fee hand value (0.9 * 1.2 = 1.08)
    assert nav.iloc[2] < 1.08


def test_v12_fee_anchors_pre_registered():
    # v1.2 ruling 2026-11-19: regime-conditional anchors, disclosure-not-selection
    from data.short_leg import (
        FEE_ANCHORS,
        FEE_ANNUAL_DEFAULT,
        FEE_ANNUAL_SENSITIVITY,
        FEE_M1_SNAPSHOT,
    )

    assert FEE_ANCHORS["headline_3yr"] == pytest.approx(0.010)
    assert FEE_ANCHORS["wf_default"] == pytest.approx(0.025)
    assert FEE_ANCHORS["pessimistic"] == pytest.approx(0.030)
    assert FEE_ANNUAL_DEFAULT == pytest.approx(FEE_ANCHORS["wf_default"])
    assert FEE_M1_SNAPSHOT == pytest.approx(0.0125)  # committed m1b/M1 snapshot
    lo, hi = min(FEE_ANNUAL_SENSITIVITY), max(FEE_ANNUAL_SENSITIVITY)
    assert lo == pytest.approx(0.005) and hi == pytest.approx(0.030)
    for a in FEE_ANCHORS.values():
        assert any(abs(a - s) < 1e-12 for s in FEE_ANNUAL_SENSITIVITY)
