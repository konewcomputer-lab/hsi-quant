"""Cross-market condition builders for registry v3 (R3b, Qoder sign-off).

Alignment discipline (r3_spec.alignment): non-HK sources are shifted by one
OWN-calendar bar BEFORE reindexing onto the HSI calendar with ffill, so HSI
day t only ever reads an external close dated t-1 or earlier (causal by
construction, holidays included). HK-listed sources are same-day. Every
output is bool, no NaN, warm-up clipped - same guarantees as
features/conditions.py, and the same no-lookahead battery applies.
"""

import pandas as pd

from features.conditions import build_condition as build_v2
from features.indicators import expanding_pct_rank

V3_KINDS = ("hsi_gap_reclaim", "ext_overnight_state", "ext_pct_expanding",
            "ext_mom_state", "ext_relstr_state")


def align_series(ext: pd.Series, hsi_idx: pd.DatetimeIndex, shift: bool = True) -> pd.Series:
    """Causally reindex an external series onto the HSI calendar.

    shift=True -> HSI day t reads the external bar dated t-1 or earlier.
    """
    s = ext.sort_index()
    if shift:
        s = s.shift(1)  # own-calendar shift BEFORE reindex (lookahead guard)
    return s.reindex(hsi_idx).ffill()


def build_v3_condition(entry: dict, frames: dict) -> pd.Series:
    kind = entry["kind"]
    p = entry["params"]
    close = frames["hsi_close"]
    if kind == "hsi_gap_reclaim":
        gap = float(p["gap_pct"]) / 100.0  # registry semantics: gap_pct is in PERCENT
        prev_close = close.shift(1)
        trig = (frames["hsi_open"] <= (1.0 + gap) * prev_close) & (close > frames["hsi_open"])
        out = trig.fillna(False).astype(bool)
    elif kind == "ext_overnight_state":
        s = frames[entry["source"]]
        ret = s.pct_change(int(p.get("n", 1)))
        out = (ret < 0 if p.get("invert") else ret > 0).fillna(False).astype(bool)
    elif kind == "ext_pct_expanding":
        s = frames[entry["source"]]
        rank = expanding_pct_rank(s, int(p["min_periods"]))
        out = rank < (1.0 - float(p["pct"])) if p.get("invert") else rank > float(p["pct"])
        out = out.fillna(False).astype(bool)
    elif kind == "ext_mom_state":
        s = frames[entry["source"]]
        n = int(p["n"])
        mom = s / s.shift(n) - 1.0
        out = (mom < 0 if p.get("invert") else mom > 0).fillna(False).astype(bool)
    elif kind == "ext_relstr_state":
        s = frames[entry["source"]]
        n = int(p["n"])
        ratio = s / close
        rel = ratio / ratio.shift(n) - 1.0
        out = (rel < 0 if p.get("invert") else rel > 0).fillna(False).astype(bool)
    else:
        raise KeyError(f"unknown v3 kind: {kind}")
    warmup = int(entry["warmup_days"])
    if warmup > 0:
        out.iloc[:warmup] = False  # hard warm-up clip (same as v2)
    return out


def build_any(entry: dict, frames: dict) -> pd.Series:
    """Dispatch one registry entry (any version) to the right builder."""
    if entry["kind"] in V3_KINDS:
        return build_v3_condition(entry, frames)
    return build_v2(entry, frames["hsi_close"], frames["hsi_high"], frames["hsi_low"])
