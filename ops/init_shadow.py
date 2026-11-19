"""One-time shadow initialization (Qoder R3b shadow start order, 2026-11-19).

Freezes the R3 L top-3 universe into report/shadow-config.json, computes the
start date (next HK trading day after 2026-11-19), records the source commit
hash, and archives the R1-era dry-run artifact. The locked r3_spec is NOT
modified. Rerunning this script is idempotent only before the first shadow
log line exists; after that the config must never change.
"""

import json
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from research.spec import load_named

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "report" / "shadow-config.json"
LOG_PATH = ROOT / "report" / "shadow-log.jsonl"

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
    picks = cand["selected"]["L|long_flat"]["picks"]
    start = next_hk_trading_day(pd.Timestamp("2026-11-19"))
    assert str(start.date()) == "2026-11-20"  # Fri, no HK holiday in November

    # archive the R1-era dry-run artifact (retired from active shadow)
    old = ROOT / "report" / "signal-dryrun.json"
    if old.exists():
        archive = ROOT / "report" / "signal-dryrun-r1-era.json"
        archive.write_text(old.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"archived R1-era dry-run -> {archive.name}")

    config = {
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "universe_source": "report/r3-candidates.json selected L|long_flat picks",
        "source_commit_hash": _git_head(),
        "start_date": str(start.date()),
        "candidate_ids": [p["id"] for p in picks],
        "candidates": [
            {k: p[k] for k in ("id", "entry", "bucket", "exit", "filters", "direction",
                               "sharpe", "maxdd", "n_trades", "dsr_p_perbucket",
                               "constraint_fails", "slot")}
            for p in picks
        ],
        "permutation_note": (
            "the three recorded top-3 ids are order-permutations of one filter-set "
            "(identical metrics); frozen exactly as recorded per the order"
        ),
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
            "R1_L_family": "retired from active shadow; history preserved in "
                           "report/signal-dryrun-r1-era.json + git history",
            "R2": "never in any shadow universe (in-sample artifacts only)",
        },
        "r3_spec_untouched": "research/r3_spec.yaml v1.0.0 lock 31de1124f674 unchanged",
    }
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {CONFIG_PATH.name}: start={config['start_date']} "
          f"ids={len(config['candidate_ids'])} src={config['source_commit_hash'][:12]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
