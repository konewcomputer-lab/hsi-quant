"""Loader for locked research specs (m3_spec.yaml, m4_spec.yaml - sha256-locked)."""

import hashlib
import json
import sys
from pathlib import Path

import yaml

SPEC_PATH = Path(__file__).resolve().parent / "m3_spec.yaml"
LOCK_PATH = Path(__file__).resolve().parent / "m3_spec.lock.json"

_NAMED = {
    "m3": (SPEC_PATH, LOCK_PATH, ("version", "horizons", "methods", "fdr", "subperiods",
                                  "stability", "exclusions", "gate", "sample")),
    "m4": (Path(__file__).resolve().parent / "m4_spec.yaml",
           Path(__file__).resolve().parent / "m4_spec.lock.json",
           ("version", "search_space", "walk_forward", "selection", "batteries", "protections")),
    "m5": (Path(__file__).resolve().parent / "m5_spec.yaml",
           Path(__file__).resolve().parent / "m5_spec.lock.json",
           ("version", "final_evaluation", "daily_signal", "nightly_ops")),
    "r2": (Path(__file__).resolve().parent / "r2_spec.yaml",
           Path(__file__).resolve().parent / "r2_spec.lock.json",
           ("version", "authorization", "search_space", "windows", "success_criteria", "outputs")),
    "r3": (Path(__file__).resolve().parent / "r3_spec.yaml",
           Path(__file__).resolve().parent / "r3_spec.lock.json",
           ("version", "era_rule", "search_space", "walk_forward", "selection",
            "final_verdict", "hard_ban")),
    "r2c": (Path(__file__).resolve().parent / "r2c_spec.yaml",
            Path(__file__).resolve().parent / "r2c_spec.lock.json",
            ("version", "authorization", "label", "target", "window_3y",
             "effective_strategy_gate", "selection", "outputs")),
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_named(name: str) -> dict:
    spec_path, lock_path, required = _NAMED[name]
    data = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    for key in required:
        if key not in data:
            raise ValueError(f"{name} spec missing key: {key}")
    return data


def verify_named_lock(name: str) -> list[str]:
    _, lock_path, _ = _NAMED[name]
    if not lock_path.exists():
        return [f"lock file missing: {lock_path.name}"]
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    data = load_named(name)
    problems = []
    if _sha256(_NAMED[name][0]) != lock.get("sha256"):
        problems.append(f"{name} spec sha256 mismatch vs lock")
    if data["version"] != lock.get("version"):
        problems.append(f"{name} spec version mismatch vs lock")
    return problems


def write_named_lock(name: str) -> dict:
    data = load_named(name)
    _, lock_path, _ = _NAMED[name]
    lock = {"version": data["version"], "sha256": _sha256(_NAMED[name][0])}
    lock_path.write_text(json.dumps(lock, indent=2, sort_keys=True), encoding="utf-8")
    return lock


# ---- m3-era function names kept for backward compatibility ----

REQUIRED_KEYS = ("version", "horizons", "methods", "fdr", "subperiods", "stability",
                 "exclusions", "gate", "sample")


def sha256_of_spec(path: Path = SPEC_PATH) -> str:
    return _sha256(path)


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
    return verify_named_lock("m3")


def write_lock() -> dict:
    return write_named_lock("m3")


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] not in ("lock", "check") or (
        len(argv) > 2 and argv[2] not in _NAMED
    ):
        print("usage: python -m research.spec [lock|check] [m3|m4]")
        return 2
    name = argv[2] if len(argv) > 2 else "m3"
    if argv[1] == "lock":
        lock = write_named_lock(name)
        print(f"wrote {name} lock: version={lock['version']} sha256={lock['sha256'][:12]}")
        return 0
    problems = verify_named_lock(name)
    for p in problems:
        print(f"[FAIL] {p}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
