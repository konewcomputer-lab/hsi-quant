"""Hash regression: parquet cache must match manifest sha256 (plan-v1.1 §2)."""

import re

from data import cache


def test_manifest_exists_and_wellformed():
    manifest = cache.load_manifest()
    files = manifest.get("files", {})
    assert files, "cache manifest is empty - run: uv run python -m ops.update_data"
    for name, entry in files.items():
        assert re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]), f"bad sha256 field for {name}"
        assert int(entry["rows"]) > 0, f"non-positive row count for {name}"
        assert (cache.CACHE_DIR / entry["file"]).exists(), f"missing cache file for {name}"


def test_cache_files_match_manifest():
    problems = cache.verify_cache()
    assert problems == [], "cache/manifest mismatch: " + "; ".join(problems)
