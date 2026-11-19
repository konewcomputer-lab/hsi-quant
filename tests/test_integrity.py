"""Integrity checkers on a toy frame with known planted anomalies."""

import pandas as pd
import pytest

from data.integrity import ohlc_integrity, open_quality, source_diff


def _toy() -> pd.DataFrame:
    idx = pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"])
    return pd.DataFrame(
        {
            "open": [100.0, 0.0, 98.0],
            "high": [101.0, 105.0, 99.0],
            "low": [99.0, 100.0, 100.0],  # row 3: low(100) > high(99)
            "close": [100.0, 104.0, 98.5],
            "adj_close": [100.0, 104.0, 98.5],
            "volume": [0.0, 1000.0, 0.0],
        },
        index=idx,
    )


def test_ohlc_integrity_flags_planted_issues():
    res = ohlc_integrity(_toy())
    assert res["rows"] == 3
    assert res["zero_open"] == 1  # 2024-01-02 open == 0
    assert res["nonpos_open"] == 1
    assert res["low_gt_high"] == 1  # 2024-01-03
    assert res["open_out_of_lo_hi"] == 2  # open 0 < low 100; open 98 < low 100
    assert res["open_eq_close"] == 1  # day1 open 100 == close 100
    assert res["nonpos_close"] == 0
    assert res["extreme_move_days_gt5pct"] == 1  # 98.5/104 - 1 = -5.29%
    assert res["volume_zero_rows"] == 2


def test_open_quality_gap_stats():
    res = open_quality(_toy())
    assert res["available"] is True
    assert res["zero_or_nonpos"] == 1
    assert res["open_out_of_lo_hi"] == 2
    assert res["open_eq_prev_close"] == 0
    # open 0 vs prev close 100 -> |gap| = 100% = 10000 bp
    assert res["abs_gap_max_bp"] == pytest.approx(10000.0)


def test_source_diff_known_mismatch():
    a = _toy()
    b = _toy().copy()
    b.loc["2024-01-03", "close"] = 99.0  # 0.5/98.5 = 50.76bp diff on one day
    res = source_diff(a, b)
    assert res["common_days"] == 3
    assert res["only_in_a"] == 0
    assert res["only_in_b"] == 0
    assert res["max_abs_diff_bp"] == pytest.approx(50.7614213, rel=1e-4)
    assert res["max_abs_diff_date"] == "2024-01-03"
    assert res["pct_days_gt_10bp"] == pytest.approx(100.0 / 3.0, rel=1e-3)
