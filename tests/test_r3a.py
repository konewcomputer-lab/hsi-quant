"""R3a tests: feasibility JSON (coverage-only, ban-structurally-enforced),
registry v3 proposal structure, r3 spec DRAFT (explicitly unlocked)."""

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]

PERF_KEYS = {"sharpe", "total_return", "maxdd", "profit_factor", "cagr", "sortino"}


def test_feasibility_coverage_only_and_complete():
    d = json.loads((ROOT / "report" / "r3-feasibility.json").read_text(encoding="utf-8"))
    assert d["ban_compliance"].startswith("no strategy return")
    assert len(d["candidates"]) == 16
    ok = 0
    for name, c in d["candidates"].items():
        assert not (set(c.keys()) & PERF_KEYS), f"performance key leaked: {name}"
        if c["status"] == "ok":
            ok += 1
            for k in ("rows", "start", "end", "zero_volume_ratio",
                      "overlap_vs_hsi", "wf_1995_2019_ready"):
                assert k in c, f"missing {k} in {name}"
    assert ok >= 13  # 13 of 16 fetched; USDCNH and ^HSTECH fail honestly
    assert d["candidates"]["hstech_3033"]["status"] == "ok"
    assert d["candidates"]["usdcnh"]["status"] == "fetch_failed"
    assert d["candidates"]["hstech"]["status"] == "fetch_failed"
    assert "OUT_OF_SCOPE" in d["constituents_point_in_time"]["verdict"]


def test_registry_v3_proposal_structure():
    p = yaml.safe_load(
        (ROOT / "features" / "registry-v3-proposal.yaml").read_text(encoding="utf-8")
    )
    assert p["status"] == "PROPOSAL_ONLY"
    assert p["proposed_registry_version"] == "3.0.0"
    for e in p["primary_additions"]:
        for k in ("id", "kind", "role", "alignment", "warmup_days", "rationale"):
            assert k in e, f"primary missing {k}"
        assert e["role"] == "entry"
    for e in p["secondary_additions"]:
        for k in ("id", "kind", "source", "alignment", "warmup_days", "rationale"):
            assert k in e, f"filter missing {k}"
        assert e["alignment"] in ("shift_1", "same_day")
    excluded = {e["id"]: e for e in p["excluded_or_dropped"]}
    assert excluded["hstech_hsi_ratio"]["status"] == "EXCLUDED_FROM_R3B_RECOMMENDATION"
    assert excluded["cnh_mom20_state"]["status"] == "DROPPED_SOURCE_INFEASIBLE"
    # wf-ready filters must be a strict subset of probed-ready sources
    ready = {e["id"] for e in p["secondary_additions"] if e["wf_1995_2019_ready"]}
    assert "vix_pct_expanding_above_80" in ready
    assert "gc_mom20_state_up" not in ready  # usable only from 2000-09


def test_r3_spec_is_draft_and_unlocked():
    spec = yaml.safe_load((ROOT / "research" / "r3_spec.yaml").read_text(encoding="utf-8"))
    assert spec["status"].startswith("DRAFT - awaiting Qoder sign-off")
    assert spec["version"] == "0.1.0-DRAFT"
    # the whole point: no lock exists until Qoder signs off
    assert not (ROOT / "research" / "r3_spec.lock.json").exists()
    assert "FORWARD SHADOW ONLY" in spec["final_verdict_draft"]["method"]
    assert spec["final_verdict_draft"]["minimum_duration_months"] == 12
    assert spec["final_verdict_draft"]["minimum_trades_before_ruling"] == {"S": 30, "L": 10}
    assert "2020+" in spec["validation_draft"]["hard_ban"]
    assert "R1 selection basis" in spec["validation_draft"]["cross_round_reuse_disclosure"]
    assert spec["search_space_draft"]["late_coverage_era_rule"] == "PENDING_QODER_CHOICE"
