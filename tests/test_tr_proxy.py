"""Synthetic total-return proxy (plan-v1.1 §8 pre-2000 fallback): hand-calc checks."""

import pandas as pd
import pytest

from data.tr_proxy import YIELD_DEFAULT, synthetic_tr


def _closes(values: list[float]) -> pd.Series:
    idx = pd.date_range("2024-01-01", periods=len(values), freq="D")
    return pd.Series(values, index=idx, dtype="float64")


def test_two_day_hand_calc():
    # closes 100 -> 101 (+1%) -> 100.495 (101*0.995, i.e. -0.5%); yield 3.5%/yr
    f = YIELD_DEFAULT / 252.0
    tr = synthetic_tr(_closes([100.0, 101.0, 100.495]))
    assert tr.iloc[0] == pytest.approx(1.0)
    assert tr.iloc[1] == pytest.approx(1.01 + f)
    assert tr.iloc[2] == pytest.approx((1.01 + f) * (1 - 0.005 + f))


def test_flat_price_accrues_yield_only():
    f = YIELD_DEFAULT / 252.0
    tr = synthetic_tr(_closes([100.0, 100.0, 100.0, 100.0]))
    assert tr.iloc[-1] == pytest.approx((1.0 + f) ** 3)


def test_yield_is_labeled_assumption():
    # §8: synthetic TR is a labeled fallback only, pending Qoder confirmation.
    assert YIELD_DEFAULT == pytest.approx(0.035)
