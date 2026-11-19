"""Shadow start tests: config freeze, start-date calc, append-only log, ruling guard."""

import json
from pathlib import Path

import pandas as pd
import pytest

from ops import daily_signal, init_shadow

ROOT = Path(__file__).resolve().parents[1]


def _log_lines() -> int:
    p = ROOT / "report" / "shadow-log.jsonl"
    if not p.exists():
        return 0
    return len([ln for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()])


def test_shadow_config_matches_selection():
    config = json.loads((ROOT / "report" / "shadow-config.json").read_text(encoding="utf-8"))
    cand = json.loads((ROOT / "report" / "r3-candidates.json").read_text(encoding="utf-8"))
    selected_ids = [p["id"] for p in cand["selected"]["L|long_flat"]["picks"]]
    assert config["candidate_ids"] == selected_ids
    assert len(config["candidate_ids"]) == 3
    assert len(config["source_commit_hash"]) == 40
    assert config["status"] == "SHADOW-PENDING"
    assert config["r3_spec_untouched"].startswith("research/r3_spec.yaml v1.0.0 lock 31de1124")


def test_start_date_is_next_trading_day():
    config = json.loads((ROOT / "report" / "shadow-config.json").read_text(encoding="utf-8"))
    assert config["start_date"] == "2026-11-20"  # Fri; November has no HK holiday
    assert init_shadow.next_hk_trading_day(pd.Timestamp("2026-11-19")) == pd.Timestamp("2026-11-20")
    # Friday -> Monday (weekend skip)
    assert init_shadow.next_hk_trading_day(pd.Timestamp("2026-11-20")) == pd.Timestamp("2026-11-23")
    # explicit holiday is skipped
    assert init_shadow.next_hk_trading_day(
        pd.Timestamp("2026-11-18"), holidays={"2026-11-19"}
    ) == pd.Timestamp("2026-11-20")


def test_shadow_log_append_only(tmp_path):
    log = tmp_path / "shadow-log.jsonl"
    rec = [{"candidate": "x", "trades_to_date": 0, "position_open": False,
            "entry_trigger_today": False, "exit_trigger_today": None,
            "kill_switch_status": {"active": False, "reasons": []},
            "status": "SHADOW-PENDING"}]
    assert daily_signal.append_shadow_log(log, pd.Timestamp("2026-11-20"), rec) is True
    before = log.read_text(encoding="utf-8")
    # same-date rerun: skipped, file byte-identical
    assert daily_signal.append_shadow_log(log, pd.Timestamp("2026-11-20"), rec) is False
    assert log.read_text(encoding="utf-8") == before
    # next day appends; prefix intact
    rec2 = [dict(rec[0], trades_to_date=1)]
    assert daily_signal.append_shadow_log(log, pd.Timestamp("2026-11-23"), rec2) is True
    text = log.read_text(encoding="utf-8")
    lines = [ln for ln in text.splitlines() if ln.strip()]
    assert len(lines) == 2
    assert text.startswith(before)
    assert json.loads(lines[0])["date"] == "2026-11-20"
    assert json.loads(lines[1])["date"] == "2026-11-23"


def test_ruling_eligibility_and_guard():
    config = json.loads((ROOT / "report" / "shadow-config.json").read_text(encoding="utf-8"))
    start = pd.Timestamp(config["start_date"])

    early = start + pd.DateOffset(months=11)
    el = daily_signal.ruling_eligibility(config, early, 15)
    assert el["eligible"] is False
    assert any("months" in r for r in el["reasons"])
    with pytest.raises(RuntimeError, match="promotion refused"):
        daily_signal.demand_promotion(config, early, 15)

    on_time_but_few_trades = start + pd.DateOffset(months=12)
    el2 = daily_signal.ruling_eligibility(config, on_time_but_few_trades, 9)
    assert el2["eligible"] is False
    assert any("trades" in r for r in el2["reasons"])
    with pytest.raises(RuntimeError):
        daily_signal.demand_promotion(config, on_time_but_few_trades, 9)

    ok = daily_signal.demand_promotion(config, start + pd.DateOffset(months=13), 10)
    assert ok.startswith("ELIGIBLE-FOR-RULING")  # still no auto-promotion, Qoder order only


def test_daily_signal_offline_pre_shadow(tmp_path):
    """Committed cache as_of 2026-11-18 < start 2026-11-20: PRE-SHADOW, log untouched."""
    out = tmp_path / "signal.json"
    before = _log_lines()
    rc = daily_signal.main(refresh=False, out_path=str(out))
    assert rc == 0
    d = json.loads(out.read_text(encoding="utf-8"))
    assert d["mode"] == "dry_run_shadow_only"
    assert d["shadow_start"] == "2026-11-20"
    assert len(d["candidates"]) == 3
    for c in d["candidates"]:
        assert c["status"] == "PRE-SHADOW"
        assert isinstance(c["position_open"], bool)
        assert isinstance(c["entry_trigger_today"], bool)
        assert c["kill_switch_status"]["restart"] == "manual_only_qoder_review"
    assert _log_lines() == before  # pre-start never appends
