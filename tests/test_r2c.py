"""R2c v1.1.0 tests: spec lock + new gate, consistency JSON structure, no track config."""

import json
from pathlib import Path

from research.spec import load_named, verify_named_lock

ROOT = Path(__file__).resolve().parents[1]


def test_r2c_spec_v1_1_0_locked():
    spec = load_named("r2c")
    assert spec["version"] == "1.1.0"
    q = spec["authorization"]["user_directive_quote_mc"]
    assert "當有3筆交易都賺10%" in q
    assert "輸錢>15%/次數更多" in q
    assert "交易成功次數越多越好" in q
    assert "你報俾我逐個揀" in spec["authorization"]["user_directive_quote_selection"]
    assert "Shadow模擬追蹤" in spec["authorization"]["user_directive_quote_shadow"]
    assert "NOT OOS" in spec["label"]
    gate = spec["effective_strategy_gate"]["rules"]
    assert len(gate) == 3
    assert gate[0]["id"] == "n_ge10_ge3"
    assert gate[1]["id"] == "max_single_loss_le_15pct"
    assert gate[2]["id"] == "wins_ge_losses"
    assert "單筆" in gate[1]["encoding_disclosure"]
    assert "蝕錢筆數" in gate[2]["encoding_disclosure"]
    assert "never automatic" in spec["selection"]["implementation"]
    assert verify_named_lock("r2c") == []


def test_consistency_json_v1_1_0_new_gate_fields():
    d = json.loads((ROOT / "report" / "r2c-3yr-consistency.json").read_text(encoding="utf-8"))
    r2 = json.loads((ROOT / "report" / "r2-free-search.json").read_text(encoding="utf-8"))
    union = [a for a in r2["attempts"] if a["reading_a"] or a["reading_b"]]
    assert d["spec_version"] == "1.1.0"
    assert d["universe_size"] == len(union)
    for c in d["combos"]:
        # new gate fields present
        assert "new_gate_pass" in c
        assert "ge4_tier" in c
        assert "maxDD15_alt_pass" in c
        assert "y3_trades" in c
        for k in ("wins", "losses", "max_single_loss"):
            assert k in c["y3"]
        # gate logic consistency
        if c["new_gate_pass"]:
            assert c["y3"]["n_ge10"] >= 3
            assert c["y3"]["max_single_loss"] > -0.15
            assert c["y3"]["wins"] >= c["y3"]["losses"]
    # counts present
    assert d["counts"]["new_gate_pass"] > 0
    assert d["counts"]["ge4_tier"] <= d["counts"]["new_gate_pass"]
    # ranked canonical list
    assert len(d["effective_ranked_canonical"]) > 0
    for r in d["effective_ranked_canonical"]:
        assert r["n_ge10"] >= 3
        assert r["max_single_loss"] > -0.15
        assert r["wins"] >= r["losses"]
        assert len(r["y3_trades"]) >= 3
    assert "你報俾我逐個揀" in d["selection_note"]


def test_no_r2c_shadow_track_config():
    """v1.1.0: auto-implementation cancelled; config file must NOT exist."""
    assert not (ROOT / "report" / "r2c-shadow-config.json").exists()


def test_daily_signal_is_r3_only(tmp_path):
    """daily_signal must NOT have any r2c_track key (restored to R3-only)."""
    from ops import daily_signal

    out = tmp_path / "sig.json"
    rc = daily_signal.main(refresh=False, out_path=str(out))
    assert rc == 0
    d = json.loads(out.read_text(encoding="utf-8"))
    assert "r2c_track" not in d
    assert len(d["candidates"]) == 3  # R3 only
