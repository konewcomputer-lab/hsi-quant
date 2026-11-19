"""Nightly ops pipeline (intended: HKT 22:00 local cron - scheduling deferred to Qoder).

Steps: data refresh -> cache verify -> integrity recheck -> shadow signal (dry-run)
-> git commit (push only if a remote is configured).
Offline smoke: uv run python -m ops.nightly --no-refresh --no-git --out PATH
"""

import argparse
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from data import cache as data_cache
from data import integrity as data_integrity


def run_refresh() -> list[str]:
    from ops import update_data

    rc = update_data.main()
    problems = [] if rc == 0 else ["update_data reported failures"]
    problems += list(data_cache.verify_cache())
    return problems


def integrity_recheck() -> list[str]:
    problems: list[str] = []
    hsi = data_cache.load_cache("hsi_yf")
    checks = data_integrity.ohlc_integrity(hsi)
    if checks["nan_close"] or checks["nonpos_close"] or checks["non_monotonic_dates"]:
        problems.append(f"hsi integrity: {checks}")
    return problems


def git_step(allow_push: bool) -> list[str]:
    git = shutil.which("git")
    if git is None:
        return ["git not on PATH - commit/push skipped"]
    log: list[str] = []
    stamp = datetime.now(UTC).strftime("%Y-%m-%d")
    repo = Path(__file__).resolve().parents[1]
    def _git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run([git, *args], cwd=repo, capture_output=True, text=True)
    status = _git("status", "--porcelain")
    if not status.stdout.strip():
        log.append("working tree clean - no commit needed")
        return log
    _git("add", "-A")
    commit = _git("commit", "-m", f"nightly ops: refresh + shadow signals ({stamp})")
    log.append(f"commit rc={commit.returncode}: {commit.stdout.strip()[:80]}")
    remotes = _git("remote")
    if allow_push and remotes.stdout.strip():
        push = _git("push")
        log.append(f"push rc={push.returncode}")
    elif allow_push:
        log.append("no git remote configured - push skipped")
    return log


def main(refresh: bool = True, do_git: bool = True, out_path: str | None = None) -> int:
    from ops import daily_signal

    problems: list[str] = []
    if refresh:
        problems += run_refresh()
        print(f"[refresh] problems: {problems or 'none'}")
    if not refresh:
        problems += list(data_cache.verify_cache())
    problems += integrity_recheck()
    print(f"[integrity] problems: {problems or 'none'}")
    rc = daily_signal.main(refresh=False, out_path=out_path)
    if rc != 0:
        problems.append("daily_signal failed")
    if do_git:
        for line in git_step(allow_push=True):
            print(f"[git] {line}")
    print(f"[nightly] done; problems: {problems or 'none'}")
    return 1 if problems else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-refresh", action="store_true")
    ap.add_argument("--no-git", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    sys.exit(main(refresh=not args.no_refresh, do_git=not args.no_git, out_path=args.out))
