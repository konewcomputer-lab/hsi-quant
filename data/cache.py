"""Parquet cache + SHA-256 manifest (hash regression fixture, plan-v1.1 §2).

ops.update_data refreshes cache & manifest; tests/test_cache_hash.py re-verifies.
data/cache/*.parquet + manifest.json are committed to git on purpose so the
hash regression is reproducible across clones.
"""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

CACHE_DIR = Path(__file__).resolve().parent / "cache"
MANIFEST_PATH = CACHE_DIR / "manifest.json"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest() -> dict:
    if not MANIFEST_PATH.exists():
        return {"files": {}}
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def save_manifest(manifest: dict) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")


def write_cache(name: str, df: pd.DataFrame, meta: dict) -> dict:
    """Write one cached frame + manifest entry; returns the manifest entry."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / f"{name}.parquet"
    df.to_parquet(path, engine="pyarrow", compression="zstd")
    entry = {
        **meta,
        "file": path.name,
        "sha256": _sha256(path),
        "rows": int(len(df)),
        "start": str(df.index.min().date()),
        "end": str(df.index.max().date()),
        "written_utc": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    manifest = load_manifest()
    manifest["files"][name] = entry
    save_manifest(manifest)
    return entry


def load_cache(name: str) -> pd.DataFrame:
    path = CACHE_DIR / f"{name}.parquet"
    if not path.exists():
        raise FileNotFoundError(f"cache miss: {name} ({path})")
    return pd.read_parquet(path, engine="pyarrow")


def verify_cache() -> list[str]:
    """Recompute hashes vs manifest; empty list = pass."""
    problems: list[str] = []
    manifest = load_manifest()
    for name, entry in manifest.get("files", {}).items():
        path = CACHE_DIR / entry["file"]
        if not path.exists():
            problems.append(f"{name}: file missing {entry['file']}")
            continue
        actual = _sha256(path)
        if actual != entry["sha256"]:
            problems.append(
                f"{name}: sha256 mismatch expected={entry['sha256'][:12]} actual={actual[:12]}"
            )
    listed = {e["file"] for e in manifest.get("files", {}).values()}
    for p in CACHE_DIR.glob("*.parquet"):
        if p.name not in listed:
            problems.append(f"unmanifested parquet: {p.name}")
    return problems
