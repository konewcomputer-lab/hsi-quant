"""R2c tests: spec lock, consistency JSON structure, tier3 track config, dual-track smoke."""

import json
from pathlib import Path

from ops import daily_signal

ROOT = Path(__file__).resolve().parents[1]


def test_r2c_spec_locked_and_authorized():
    from research.spec import load_named, verify_named_lock

    spec = load_named("r2c")
    assert spec["version"] == "1.0.0"
    q = spec["authorization"]["user_directive_quote"]
    assert "1,569–1,828個組合" in q
    assert "起碼成功至少3-4次就同我講" in q
    assert "去叫OPENCODE整" in q
    q2 = spec["authorization"]["user_directive_quote_2"]
    assert "只需要在HSI呢個市場用到就得" in q2
    assert "NOT OOS" in spec["label"]  # explicit non-claim, no packaging
    assert spec["criteria_3y"]["escalation_tiers"]["tier3"].startswith("5y qualifying AND >=3")
    assert spec["conditional_track"]["live_trading"].startswith("not_authorized")
    assert verify_named_lock("r2c") == []


def test_consistency_json_structure_and_counts():
    d = json.loads((ROOT / "report" / "r2c-3yr-consistency.json").read_text(encoding="utf-8"))
    r2 = json.loads((ROOT / "report" / "r2-free-search.json").read_text(encoding="utf-8"))
    union = [a for a in r2["attempts"] if a["reading_a"] or a["reading_b"]]
    assert d["universe_size"] == len(union) == 2361
    assert "NOT OOS" in d["label"]
    assert len(d["combos"]) == d["universe_size"]
    for c in d["combos"]:
        assert set(c["y5"]) >= {"reading_a", "reading_b", "total_return", "n_ge10"}
        assert set(c["y3"]) >= {"total_return", "n_trades", "n_ge10"}
        # flag consistency: both_ok requires 5y AND 3y under the SAME reading
        if c["both_ok"]:
            assert (
                (c["y5"]["reading_a"] and c["ok_a_3y"])
                or (c["y5"]["reading_b"] and c["ok_b_3y"])
            )
        if c["tier3"]:
            assert c["y3"]["n_ge10"] >= 3
    counts = d["counts"]
    assert counts["tier4"] <= counts["tier3"] <= counts["both_ok"] <= d["universe_size"]
    assert len(d["evidence_both_ok"]) == counts["both_ok"]
    rows_by_id = {c["id"]: c for c in d["combos"]}
    for e in d["evidence_both_ok"][:50]:
        assert len(e["y3_trades"]) >= 1                      # both_ok may be reading_b-only
        if rows_by_id[e["id"]]["ok_a_3y"]:
            assert len(e["y3_trades"]) >= 2                  # reading_a path needs >=2 trades
            assert rows_by_id[e["id"]]["y3"]["n_ge10"] >= 2


def test_r2c_track_config():
    cfg = json.loads((ROOT / "report" / "r2c-shadow-config.json").read_text(encoding="utf-8"))
    assert cfg["track"].startswith("R2c user-directed")
    assert "NOT OOS" in cfg["label"]
    assert "去叫OPENCODE整" in cfg["user_directive_quote"]
    assert cfg["live_trading"] == "not_authorized - shadow only"
    assert cfg["shadow_start"] == "2026-11-20"
    assert cfg["log"]["path"] == "report/r2c-shadow-log.jsonl"
    assert "never merged" in cfg["separation"]
    assert "no promotion path" in cfg["ruling"]
    keys = [(c["entry"], frozenset(c["filters"])) for c in cfg["candidates"]]
    assert len(keys) == len(set(keys)) == 3
    for c in cfg["candidates"]:
        assert c["n_ge10_3y"] >= 3  # tier3 trigger satisfied
    ks = cfg["kill_switch"]
    assert ks["consecutive_losing_trades"] == 5
    assert ks["restart"] == "manual_only_qoder_review"


def test_daily_signal_dual_track_pre_shadow(tmp_path):
    out = tmp_path / "signal.json"
    log_r3 = ROOT / "report" / "shadow-log.jsonl"
    log_r2c = ROOT / "report" / "r2c-shadow-log.jsonl"
    n_r3 = _lines(log_r3)
    n_r2c = _lines(log_r2c)
    rc = daily_signal.main(refresh=False, out_path=str(out))
    assert rc == 0
    d = json.loads(out.read_text(encoding="utf-8"))
    assert len(d["candidates"]) == 3                      # R3 track
    assert "r2c_track" in d and len(d["r2c_track"]["candidates"]) == 3
    assert d["r2c_track"]["shadow_start"] == "2026-11-20"
    for c in d["candidates"] + d["r2c_track"]["candidates"]:
        assert c["status"] == "PRE-SHADOW"                # as_of 2026-11-18 < start
        assert c["kill_switch_status"]["restart"] == "manual_only_qoder_review"
    for r in d["r2c_track"]["candidates"]:
        assert "no promotion path" in " ".join(r["ruling"]["reasons"])
    assert _lines(log_r3) == n_r3 and _lines(log_r2c) == n_r2c  # logs untouched pre-start


def _lines(p: Path) -> int:
    if not p.exists():
        return 0
    return len([ln for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()])
