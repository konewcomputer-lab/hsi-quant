"""Registry lock tests: schema, tiering discipline, gates, cost anchors (plan §3)."""

import pytest

from data import short_leg
from features.conditions import KINDS, build_condition
from features.registry import load_registry, verify_lock


@pytest.fixture(scope="module")
def data():
    return load_registry()


def _entries(data):
    return [dict(e, tier=t) for t in ("primary", "secondary") for e in data[t]]


def test_lock_file_matches(data):
    assert data["version"] == "2.0.0"
    assert verify_lock() == []


def test_unique_ids(data):
    ids = [e["id"] for e in _entries(data)]
    assert len(ids) == len(set(ids))


def test_all_kinds_implemented(data):
    for e in _entries(data):
        assert e["kind"] in KINDS, f"unimplemented kind for {e['id']}"


def test_primary_is_exactly_the_user_locked_five(data):
    fams = {e["family"] for e in data["primary"]}
    assert fams == {"trend", "momentum", "volatility"}
    ids = {e["id"] for e in data["primary"]}
    assert {"ma10_20_cross_up", "ma20_50_cross_up", "rsi9_cross_below_30",
            "macd_cross_up", "bb_meanrev_long", "bb_squeeze_long"} <= ids


def test_locked_families_never_gridded(data):
    locked = {e["id"] for e in data["primary"] if e.get("locked")}
    expected_locked = {
        "ma10_20_cross_up", "ma10_20_cross_down", "ma10_20_state_up",
        "ma20_50_cross_up", "ma20_50_cross_down", "ma20_50_state_up",
        "rsi9_cross_below_30", "rsi9_cross_above_70",
        "rsi9_state_below_30", "rsi9_state_above_70",
    }
    assert expected_locked == locked  # RSI9 + MA pairs locked, never in search grids
    for grid_id in data["plateau_checks"]:
        assert grid_id not in locked
    assert set(data["plateau_checks"]) <= {e["id"] for e in data["primary"]}


def test_plateau_grids_contain_default_and_are_small(data):
    for gid, spec in data["plateau_checks"].items():
        assert spec["default"] in spec["grid"], f"{gid} grid missing its default"
        assert 3 <= len(spec["grid"]) <= 6  # small, pre-registered, not a search space


def test_data_gates_locked(data):
    gate = data["data_gates"]["close_gate"]
    assert gate["action"] == "use_secondary_close"
    assert gate["no_silent_drop"] is True
    assert "log_row" in gate and "diff_bp" in gate["log_row"]
    assert {f["date"] for f in gate["known_flags"]} == {"2015-01-02", "2023-08-25"}
    flags = data["data_gates"]["manual_flags"]
    assert [f["date"] for f in flags] == ["1989-06-05"]
    assert "Exclude 1989-06-05" in flags[0]["action"]


def test_cost_anchors_match_code(data):
    anchors = data["cost_assumptions"]["short_fee_annual"]["anchors"]
    assert anchors["headline_3yr"] == pytest.approx(short_leg.FEE_ANCHORS["headline_3yr"])
    assert anchors["wf_default"] == pytest.approx(short_leg.FEE_ANCHORS["wf_default"])
    assert anchors["pessimistic"] == pytest.approx(short_leg.FEE_ANCHORS["pessimistic"])
    sens = data["cost_assumptions"]["short_fee_annual"]["sensitivity"]
    for a in anchors.values():
        assert any(abs(a - s) < 1e-12 for s in sens)


def test_cost_side_and_execution(data):
    assert data["cost_assumptions"]["cost_side"]["baseline"] == pytest.approx(0.001)
    ex = data["cost_assumptions"]["execution"]
    assert ex["S1"] == "t_plus_1_open"
    assert ex["S2_S3_L"] == "t_plus_1_close"


def test_search_protocol_locked(data):
    sp = data["search_protocol"]
    assert sp["entry_priority"] == "primary_only"
    assert sp["secondary_usage"] == "filters_only"
    assert sp["selection_window"] == "validation_only"
    assert sp["test_protocol"] == "test_touched_once"


def test_secondary_entries_are_filters(data):
    assert all(e.get("role") == "filter" for e in data["secondary"])
    assert all("role" not in e for e in data["primary"])  # primary = entry family


def test_every_entry_buildable_on_real_cache(data):
    import pandas as pd

    from data import cache as data_cache

    hsi = data_cache.load_cache("hsi_yf")
    close, high, low = hsi["close"], hsi["high"], hsi["low"]
    for e in _entries(data):
        out = build_condition(e, close, high, low)
        assert out.dtype == bool, e["id"]
        assert len(out) == len(close)
        assert isinstance(out.index, pd.DatetimeIndex)
