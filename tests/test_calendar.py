"""Trading-calendar utilities: weekday-gap and cross-calendar diff checks."""

import pandas as pd

from data.calendar import build_calendar, diff_calendars, gap_runs, weekday_gaps


def test_build_calendar_sorted_unique():
    d = pd.to_datetime(["2024-01-05", "2024-01-02", "2024-01-05", "2024-01-01"])
    cal = build_calendar(d)
    assert list(cal) == [
        pd.Timestamp("2024-01-01"),
        pd.Timestamp("2024-01-02"),
        pd.Timestamp("2024-01-05"),
    ]


def test_weekday_gap_finds_missing_wed_thu():
    # Mon 01, Tue 02, Fri 05, Mon 08 -> missing Wed 03 + Thu 04 (weekend 06/07 ignored)
    days = pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-05", "2024-01-08"])
    gaps = weekday_gaps(build_calendar(days))
    assert list(gaps) == [pd.Timestamp("2024-01-03"), pd.Timestamp("2024-01-04")]


def test_diff_calendars_symmetric():
    a = build_calendar(pd.to_datetime(["2024-01-01", "2024-01-02"]))
    b = build_calendar(pd.to_datetime(["2024-01-02", "2024-01-03"]))
    only_a, only_b = diff_calendars(a, b)
    assert list(only_a) == [pd.Timestamp("2024-01-01")]
    assert list(only_b) == [pd.Timestamp("2024-01-03")]


def test_gap_runs_consecutive_grouping():
    gaps = build_calendar(pd.to_datetime(["2024-01-03", "2024-01-04", "2024-01-08"]))
    runs = gap_runs(gaps)
    assert len(runs) == 2
    assert int(runs.iloc[0]["days"]) == 2
    assert int(runs.iloc[1]["days"]) == 1
