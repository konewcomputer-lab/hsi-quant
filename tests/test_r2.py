"""R2 tests: spec lock (user quote + override scope), helper units, artifact sanity."""

import json
from pathlib import Path

from ops.run_r2 import trades_meeting
from research.spec import load_named, verify_named_lock

ROOT = Path(__file__).resolve().parents[1]


def test_r2_spec_locked_and_authorized():
    r2 = load_named("r2")
    assert r2["version"] == "1.0.1"  # v1.0.1 errata: quote character fix only
    quote = r2["authorization"]["user_directive_quote"]
    assert quote.startswith("如果搵唔到")      # user's original wording (搵 U+6435)
    assert "\u640d" not in quote               # the transcribed typo (損) is gone
    assert "至少要用2個條件" in quote          # user req 1 quoted verbatim
    assert "最近3-5年內數據任試" in quote      # user req 2
    assert "獲利幅度有10%以上" in quote        # user req 3
    assert r2["authorization"]["override_scope"] == "this_round_only"
    assert r2["authorization"]["round1_artifacts_frozen"] is True
    assert verify_named_lock("r2") == []


def test_trades_meeting_threshold():
    trades = [
        {"ret": 0.12, "entry_date": "a", "exit_date": "b"},
        {"ret": 0.09, "entry_date": "c", "exit_date": "d"},
        {"ret": 0.15, "entry_date": "e", "exit_date": "f"},
    ]
    big = trades_meeting(trades, 0.10)
    assert len(big) == 2
    assert all(t["ret"] >= 0.10 for t in big)
    assert trades_meeting(trades, 0.20) == []


def test_r2_artifact_in_sample_and_constrained():
    d = json.loads((ROOT / "report" / "r2-free-search.json").read_text(encoding="utf-8"))
    assert d["label"].startswith("IN-SAMPLE")
    # errata sync: the JSON metadata quote carries the corrected character
    assert d["authorization_quote"].startswith("如果搵唔到")
    assert "\u640d" not in d["authorization_quote"]
    assert d["attempts_total"] > 5000
    for a in d["attempts"]:
        assert len(a["filters"]) >= 1          # user req 1: >=2 conditions total
        assert isinstance(a["reading_a"], bool)
        assert isinstance(a["reading_b"], bool)
    for e in d["winner_evidence"]:
        assert len(e["trades"]) == e["window"]["n_trades"]
        if e["window"]["n_ge10"] >= 2:
            assert len(e["ge10_trades"]) >= 2   # per-trade proof present
