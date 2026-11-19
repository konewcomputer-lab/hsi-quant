"""Loader for the locked M3 spec (research/m3_spec.yaml, sha256-locked)."""

import hashlib
import json
import sys
from pathlib import Path

import yaml

SPEC_PATH = Path(__file__).resolve().parent / "m3_spec.yaml"
LOCK_PATH = Path(__file__).resolve().parent / "m3_spec.lock.json"

REQUIRED_KEYS = ("version", "horizons", "methods", "fdr", "subperiods", "stability",
                 "exclusions", "gate", "sample")


def sha256_of_spec(path: Path = SPEC_PATH) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_spec(path: Path = SPEC_PATH) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    for key in REQUIRED_KEYS:
        if key not in data:
            raise ValueError(f"m3 spec missing key: {key}")
    if len(data["subperiods"]) != 4:
        raise ValueError("m3 spec must define exactly four sub-periods")
    if data["stability"]["min_significant_eras"] < 2:
        raise ValueError("stability requires >= 2 significant eras (plan §4)")
    return data


def verify_lock() -> list[str]:
    if not LOCK_PATH.exists():
        return ["lock file missing: research/m3_spec.lock.json"]
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    data = load_spec()
    problems = []
    if sha256_of_spec() != lock.get("sha256"):
        problems.append("m3 spec sha256 mismatch vs lock")
    if data["version"] != lock.get("version"):
        problems.append("m3 spec version mismatch vs lock")
    return problems


def write_lock() -> dict:
    data = load_spec()
    lock = {"version": data["version"], "sha256": sha256_of_spec()}
    LOCK_PATH.write_text(json.dumps(lock, indent=2, sort_keys=True), encoding="utf-8")
    return lock


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] not in ("lock", "check"):
        print("usage: python -m research.spec [lock|check]")
        return 2
    if argv[1] == "lock":
        lock = write_lock()
        print(f"wrote {LOCK_PATH.name}: version={lock['version']} sha256={lock['sha256'][:12]}")
        return 0
    problems = verify_lock()
    for p in problems:
        print(f"[FAIL] {p}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
