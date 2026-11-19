"""Short-leg synthesizer: hand-calculated decay checks (plan-v1.1 §9).

Pre-registered convention: r_short(t) = -r_index(t) - annual_fee/252,
NAV(t) = NAV(t-1) * (1 + r_short(t)), NAV(first date) = 1.0.
"""

import pandas as pd
import pytest

from data.short_leg import FEE_ANNUAL_DEFAULT, synth_inverse_nav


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
    # closes: 100 -> 110 (+10%) -> 88 (-20%); fee 1.25%/yr -> f = 0.0125/252
    nav = synth_inverse_nav(_closes([100.0, 110.0, 88.0]))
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
    assert FEE_ANNUAL_DEFAULT == pytest.approx(0.0125)
