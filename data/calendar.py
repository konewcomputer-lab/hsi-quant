"""Trading-calendar utilities derived from actual bar dates (M1, plan-v1.1 §2).

No external calendar dependency: HK weekday gaps include public holidays, so a
weekday gap is only a suspected data hole when another source traded that day.
"""

import numpy as np
import pandas as pd


def build_calendar(dates) -> pd.DatetimeIndex:
    idx = pd.DatetimeIndex(dates)
    return idx.normalize().unique().sort_values()


def weekday_gaps(calendar: pd.DatetimeIndex, start=None, end=None) -> pd.DatetimeIndex:
    """Weekdays (Mon-Fri) inside [start, end] that the calendar does not cover."""
    lo = pd.Timestamp(start) if start is not None else calendar.min()
    hi = pd.Timestamp(end) if end is not None else calendar.max()
    all_days = pd.date_range(lo, hi, freq="D")
    weekdays = all_days[all_days.day_of_week < 5]
    return weekdays.difference(calendar)


def diff_calendars(a: pd.DatetimeIndex, b: pd.DatetimeIndex) -> tuple:
    """Return (dates only in a, dates only in b)."""
    return a.difference(b), b.difference(a)


def gap_runs(gaps: pd.DatetimeIndex) -> pd.DataFrame:
    """Group gap dates into consecutive-day runs (holiday blocks vs data holes)."""
    if len(gaps) == 0:
        return pd.DataFrame(columns=["start", "end", "days"])
    vals = gaps.sort_values().to_numpy()
    breaks = np.diff(vals) > np.timedelta64(1, "D")
    run_id = np.concatenate(([0], np.cumsum(breaks)))
    rows = []
    for rid in np.unique(run_id):
        seg = vals[run_id == rid]
        rows.append(
            {"start": pd.Timestamp(seg[0]), "end": pd.Timestamp(seg[-1]), "days": int(len(seg))}
        )
    return pd.DataFrame(rows, columns=["start", "end", "days"])
