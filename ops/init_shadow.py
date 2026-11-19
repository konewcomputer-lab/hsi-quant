"""One-time shadow initialization + canonicalization (Qoder orders 2026-11-19).

v1.1 (shadow revision order): the v1.0 recorded top-3 were AND-commutative
permutations of ONE filter-set, i.e. a single independent strategy. The universe
is now the L passers deduped by (entry, frozenset(filters)), ranked by WF val
Sharpe, top-3 INDEPENDENT filter-sets. The selection metric, search space and
the locked r3_spec are unchanged - canonicalization only. start_date stays
2026-11-20; the shadow log is still empty, so no shadow data is lost.

The script refuses to rewrite the config once the log has records.
"""

import json
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from research.spec import load_named
from research.walk_forward import dsr_probability

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "report" / "shadow-config.json"
LOG_PATH = ROOT / "report" / "shadow-log.jsonl"
N_VAL_DAYS = 6300  # 25 WF folds 1995..2019 (matches the R3b selection record)

# HK public holidays: November has none (standard HKSAR calendar); the nightly
# refresh validates the chosen day against actual ^HSI bar dates (self-correcting).
HK_HOLIDAYS_LATE_2026: set[str] = set()


def next_hk_trading_day(after: pd.Timestamp, holidays: set[str] | None = None) -> pd.Timestamp:
    """Next Mon-Fri strictly after `after`, skipping the given holiday set."""
    hol = holidays if holidays is not None else HK_HOLIDAYS_LATE_2026
    d = pd.Timestamp(after).normalize() + pd.Timedelta(days=1)
    while d.day_of_week >= 5 or str(d.date()) in hol:
        d += pd.Timedelta(days=1)
    return d


def _git_head() -> str:
    git = shutil.which("git") or str(Path.home() / "AppData/Local/Programs/Git/cmd/git.exe")
    out = subprocess.run([git, "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    return out.stdout.strip()


def main() -> int:
    if LOG_PATH.exists() and LOG_PATH.read_text(encoding="utf-8").strip():
        print("[REFUSE] shadow log already has records - config is frozen")
        return 1
    r3 = load_named("r3")
    cand = json.loads((ROOT / "report" / "r3-candidates.json").read_text(encoding="utf-8"))
    start = next_hk_trading_day(pd.Timestamp("2026-11-19"))
    assert str(start.date()) == "2026-11-20"  # Fri, no HK holiday in November

    # ---- canonicalization (Qoder shadow revision order) ----
    l_passers = [a for a in cand["attempts"]
                 if a["bucket"] == "L" and a["constraints_ok"]]
    best_by_set: dict = {}
    for a in l_passers:
        key = (a["entry"], frozenset(a["filters"]))
        cur = best_by_set.get(key)
        if cur is None or a["sharpe"] > cur["sharpe"]:
            best_by_set[key] = a
    picks = sorted(best_by_set.values(), key=lambda a: a["sharpe"], reverse=True)[:3]
    assert len({(p["entry"], frozenset(p["filters"])) for p in picks}) == 3

    sigma_l = cand["dsr_inputs_per_bucket"]["L"]["sigma_daily"]
    n_trials = cand["dsr_inputs_per_bucket"]["L"]["n_trials_total"]
    old_ids = [p["id"] for p in cand["selected"]["L|long_flat"]["picks"]]

    config = {
        "config_version": "1.1",
        "config_history": [
            {
                "version": "1.0",
                "candidate_ids": old_ids,
                "superseded_reason": (
                    "AND-commutative permutations of one filter-set (identical "
                    "strategy); canonicalized per Qoder shadow revision order "
                    "before the log started (no shadow data loss)"
                ),
            }
        ],
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "universe_source": (
            "report/r3-candidates.json: L passers deduped by "
            "(entry, frozenset(filters)), ranked by WF val Sharpe, top-3 "
            "independent filter-sets"
        ),
        "canonicalization": {
            "rule": "AND filters are commutative; order-permutations collapse",
            "dedup_key": "entry + frozenset(filters)",
            "selection_metric": (
                "unchanged (wf_val_sharpe); r3_spec v1.0.0 lock 31de1124f674 "
                "untouched - canonicalization only, not a new search"
            ),
        },
        "source_commit_hash": _git_head(),
        "start_date": str(start.date()),
        "candidate_ids": [p["id"] for p in picks],
        "candidates": [
            {
                "id": p["id"], "entry": p["entry"], "bucket": p["bucket"],
                "exit": p["exit"], "filters": p["filters"], "direction": p["direction"],
                "sharpe": p["sharpe"], "maxdd": p["maxdd"], "n_trades": p["n_trades"],
                "dsr_p_perbucket": dsr_probability(p["sharpe"], N_VAL_DAYS, sigma_l, n_trials),
                "constraint_fails": p["constraint_fails"],
                "slot": "passing",
            }
            for p in picks
        ],
        "ruling_eligibility": {
            "rule": "start_date + 12 months AND >=10 completed trades",
            "min_months": 12,
            "min_trades_L": 10,
        },
        "promotion_criteria": r3["final_verdict"]["promotion_criteria"],
        "kill_switch": {
            "source": "m5_spec.daily_signal.kill_switch (unchanged)",
            "consecutive_losing_trades": 5,
            "rolling_maxdd_breach": "candidate wf maxdd * 1.5",
            "restart": "manual_only_qoder_review",
        },
        "status": "SHADOW-PENDING",
        "log": {
            "path": "report/shadow-log.jsonl",
            "policy": "append-only; one record per trading day; same-date reruns skipped",
        },
        "retired_universe": {
            "R1_L_family": (
                "retired from active shadow; history preserved in "
                "report/signal-dryrun-r1-era.json + git history"
            ),
            "R2": "never in any shadow universe (in-sample artifacts only)",
        },
        "r3_spec_untouched": "research/r3_spec.yaml v1.0.0 lock 31de1124f674 unchanged",
    }
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote shadow-config v1.1: start={config['start_date']} "
          f"ids={len(config['candidate_ids'])} src={config['source_commit_hash'][:12]}")
    for p in picks:
        print(f"  {p['id']}  shp={p['sharpe']:+.3f} n={p['n_trades']} "
              f"dd={p['maxdd']:+.2%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
