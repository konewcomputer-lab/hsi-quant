"""Refresh the parquet cache from all sources (plan-v1.1 §2).

Run: uv run python -m ops.update_data
Primary ^HSI via yfinance; stooq cross-check; akshare optional (not a locked dep).
Writes data/cache/*.parquet + manifest.json with sha256 for hash regression tests.
If 7300.HK (plan §9 short-leg reference) is unavailable, fetch 7500.HK as a
clearly-labeled fallback reference only.
"""

import sys
import time

from data import cache, fetch

SOURCES: list[tuple[str, str, str]] = [
    ("hsi_yf", "yf", "^HSI"),
    ("hsi_stooq", "stooq", "^hsi"),
    ("tr2800_yf", "yf", "2800.HK"),
    ("inv7300_yf", "yf", "7300.HK"),
]


def _fetch_one(kind: str, symbol: str):
    if kind == "yf":
        return fetch.fetch_yf(symbol)
    if kind == "stooq":
        return fetch.fetch_stooq(symbol)
    if kind == "akshare":
        return fetch.fetch_akshare(symbol)
    raise ValueError(f"unknown source kind: {kind}")


def main() -> int:
    failures: list[str] = []
    inv_ok = False
    for name, kind, symbol in SOURCES:
        df = None
        for attempt in (1, 2):
            try:
                df = _fetch_one(kind, symbol)
                break
            except Exception as exc:
                if attempt == 1:
                    time.sleep(5.0)
                else:
                    failures.append(f"{name} ({kind}:{symbol}): {exc!r}")
        if df is None or len(df) == 0:
            print(f"[FAIL] {name} ({kind}:{symbol})")
            continue
        if name == "inv7300_yf":
            inv_ok = True
        entry = cache.write_cache(name, df, {"source": kind, "symbol": symbol})
        print(
            f"[OK]   {name} ({kind}:{symbol}) rows={entry['rows']} "
            f"{entry['start']}..{entry['end']}"
        )

    if not inv_ok:
        print("[WARN] 7300.HK unavailable; trying 7500.HK as labeled fallback reference")
        df = None
        try:
            df = _fetch_one("yf", "7500.HK")
        except Exception as exc:
            print(f"[SKIP] 7500.HK fallback failed: {exc!r}")
        if df is not None and len(df):
            entry = cache.write_cache(
                "inv7500_yf",
                df,
                {"source": "yf", "symbol": "7500.HK", "role": "short-leg fallback ref"},
            )
            print(f"[OK]   inv7500_yf rows={entry['rows']} {entry['start']}..{entry['end']}")

    try:
        import akshare  # noqa: F401
    except ImportError:
        print("[SKIP] akshare not installed (optional third source; stooq is the cross-check)")
    else:
        df = None
        try:
            df = _fetch_one("akshare", "HSI")
        except Exception as exc:
            print(f"[SKIP] akshare installed but fetch failed: {exc!r}")
        if df is not None and len(df):
            entry = cache.write_cache("hsi_ak", df, {"source": "akshare", "symbol": "HSI"})
            print(f"[OK]   hsi_ak rows={entry['rows']} {entry['start']}..{entry['end']}")

    problems = cache.verify_cache()
    if problems:
        print(f"[WARN] cache verify problems: {problems}")
    for f in failures:
        print(f"[FAIL] {f}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
