"""Registry loader/validator: pre-registered conditions, version + sha256 locked.

CLI:
  uv run python -m features.registry lock    # write features/registry.lock.json
  uv run python -m features.registry check   # verify lock (also enforced in pytest)
"""

import hashlib
import json
import sys
from pathlib import Path

import yaml

REGISTRY_PATH = Path(__file__).resolve().parent / "registry.yaml"
LOCK_PATH = Path(__file__).resolve().parent / "registry.lock.json"

REQUIRED_SECTIONS = (
    "version",
    "rules",
    "primary",
    "secondary",
    "plateau_checks",
    "data_gates",
    "cost_assumptions",
    "search_protocol",
)
ENTRY_REQUIRED_FIELDS = ("id", "kind", "family", "params", "warmup_days")


def sha256_of_registry(path: Path = REGISTRY_PATH) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(data: dict) -> None:
    for section in REQUIRED_SECTIONS:
        if section not in data:
            raise ValueError(f"registry missing section: {section}")
    entries = list(data["primary"]) + list(data["secondary"])
    ids = [e["id"] for e in entries]
    if len(ids) != len(set(ids)):
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        raise ValueError(f"duplicate registry ids: {dupes}")
    for e in entries:
        for field in ENTRY_REQUIRED_FIELDS:
            if field not in e:
                raise ValueError(f"entry {e.get('id')} missing field: {field}")
        if int(e["warmup_days"]) < 0:
            raise ValueError(f"entry {e['id']} bad warmup_days")
    # tiering discipline: only MACD/BB get plateau grids; locked families never do
    for grid_id in data["plateau_checks"]:
        if grid_id not in ids:
            raise ValueError(f"plateau grid references unknown id: {grid_id}")
        owner = next(e for e in entries if e["id"] == grid_id)
        if owner.get("locked"):
            raise ValueError(f"locked entry {grid_id} must not have a search/plateau grid")
    # every known manual flag date must be a real ISO date string
    for flag in data["data_gates"].get("manual_flags", []):
        if len(flag["date"]) != 10:
            raise ValueError(f"manual flag date not ISO: {flag['date']}")


def load_registry(path: Path = REGISTRY_PATH) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    validate(data)
    return data


def verify_lock() -> list[str]:
    """Empty list = registry file matches the committed lock."""
    problems: list[str] = []
    if not LOCK_PATH.exists():
        return ["lock file missing: features/registry.lock.json"]
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    actual = sha256_of_registry()
    if actual != lock.get("sha256"):
        problems.append(
            f"registry sha256 mismatch: expected={lock.get('sha256', '')[:12]} actual={actual[:12]}"
        )
    data = load_registry()
    if data["version"] != lock.get("version"):
        problems.append(f"version mismatch: lock={lock.get('version')} registry={data['version']}")
    return problems


def write_lock() -> dict:
    data = load_registry()
    lock = {
        "version": data["version"],
        "sha256": sha256_of_registry(),
        "locked_at_utc": data.get("locked_at_utc"),
    }
    LOCK_PATH.write_text(json.dumps(lock, indent=2, sort_keys=True), encoding="utf-8")
    return lock


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] not in ("lock", "check"):
        print("usage: python -m features.registry [lock|check]")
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
