"""M5 tests: spec lock, kill-switch units, final-eval record sanity, signal smoke."""

import json
from pathlib import Path

import numpy as np
import pytest

from ops import daily_signal
from research.spec import load_named, verify_named_lock

ROOT = Path(__file__).resolve().parents[1]


def test_m5_spec_locked():
    m5 = load_named("m5")
    assert m5["version"] == "1.0.0"
    assert int(m5["final_evaluation"]["allowed_runs"]) == 1
    ks = m5["daily_signal"]["kill_switch"]
    assert int(ks["consecutive_losing_trades"]) == 5
    assert ks["restart"] == "manual_only_qoder_review"
    assert m5["nightly_ops"]["steps"] == [
        "update_data", "cache_verify", "integrity_recheck", "signal_dryrun", "git_commit"
    ]
    assert verify_named_lock("m5") == []


def test_final_eval_record_is_consumed_and_sane():
    d = json.loads((ROOT / "report" / "final-eval.json").read_text(encoding="utf-8"))
    assert d["test_once_consumed"] is True
    assert len(d["candidates"]) == 12
    # regression for the VOID run #1 whipsaw bug: buy-hold totals must be physical
    for name, b in d["benchmarks"].items():
        assert abs(b["total_return"]) < 1.0, f"impossible benchmark: {name}"
    tf = {c["id"]: c for c in d["candidates"]}
    l1 = "ma20_50_state_up|L|opposite|adx14_state_above_25,price_above_ma200"
    assert tf[l1]["test_full"]["n_trades"] < 30  # LOW-CONF by construction


def test_consecutive_losing_trades():
    t = [{"ret": r} for r in (0.01, -0.02, -0.03)]
    assert daily_signal.consecutive_losing_trades(t) == 2
    t2 = [{"ret": r} for r in (0.01, -0.02, 0.03)]
    assert daily_signal.consecutive_losing_trades(t2) == 0
    assert daily_signal.consecutive_losing_trades([]) == 0


def test_window_maxdd_known():
    f = np.array([1.0, 1.1, 0.99, 1.0])
    # equity: 1.0 -> 1.1 -> 1.089 -> 1.089; peak 1.1; dd = 1.089/1.1 - 1
    assert daily_signal.window_maxdd(f) == pytest.approx(1.089 / 1.1 - 1.0)
    assert daily_signal.window_maxdd(np.array([])) == 0.0


def test_daily_signal_dryrun_smoke(tmp_path):
    """Updated for the R3 shadow universe: config-driven, PRE-SHADOW before start."""
    out = tmp_path / "signal.json"
    rc = daily_signal.main(refresh=False, out_path=str(out))
    assert rc == 0
    d = json.loads(out.read_text(encoding="utf-8"))
    assert d["mode"] == "dry_run_shadow_only"
    assert d["shadow_start"] == "2026-11-20"
    assert len(d["candidates"]) == 3
    for c in d["candidates"]:
        assert c["status"] == "PRE-SHADOW"  # committed cache as_of 2026-11-18
        assert isinstance(c["position_open"], bool)
        assert isinstance(c["entry_trigger_today"], bool)
        assert c["kill_switch_status"]["restart"] == "manual_only_qoder_review"
    assert "No deployable strategy" in d["disclaimer"]
