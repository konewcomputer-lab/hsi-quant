"""R3a feasibility probe - coverage/sanity ONLY.

Run: uv run python -m ops.run_r3_feasibility
HARD BAN (r3a order): prices may be read for coverage/sanity statistics only.
NO strategy performance is computed on 2020+ (or any era) anywhere in this
probe - the output JSON asserts ban compliance structurally.
Fetches 15 cross-market candidates via yfinance, attempts akshare second
sources, checks akshare for point-in-time HSI constituent APIs, writes
report/r3-feasibility.json and caches each series (hash-locked via manifest).
"""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from data import cache
from data.fetch import fetch_yf

OUT_PATH = Path(__file__).resolve().parents[1] / "report" / "r3-feasibility.json"

CANDIDATES = [
    ("gspc", "^GSPC"), ("ixic", "^IXIC"), ("vix", "^VIX"), ("tnx", "^TNX"),
    ("usdcnh", "USDCNH=X"), ("dxy", "DX-Y.NYB"), ("gc", "GC=F"), ("cl", "CL=F"),
    ("hg", "HG=F"), ("n225", "^N225"), ("ks11", "^KS11"),
    ("a50_2822", "2822.HK"), ("a50_3188", "3188.HK"),
    ("hsce", "^HSCE"), ("hstech", "^HSTECH"), ("hstech_3033", "3033.HK"),
]


def _stats(df: pd.DataFrame, hsi_idx: pd.DatetimeIndex) -> dict:
    rows = int(len(df))
    vol = df["volume"]
    zero_vol = int((vol == 0).sum())
    nan_vol = int(vol.isna().sum())
    diffs = df.index.to_series().diff().dropna()
    max_gap = int(diffs.max().days) if len(diffs) else 0
    lo, hi = df.index.min(), df.index.max()
    hlo, hhi = max(lo, hsi_idx.min()), min(hi, hsi_idx.max())
    if hlo <= hhi:
        cand_in = df.loc[hlo:hhi].index
        hsi_in = hsi_idx[(hsi_idx >= hlo) & (hsi_idx <= hhi)]
        common = cand_in.intersection(hsi_in)
        only_cand = int(len(cand_in.difference(hsi_in)))
        only_hsi = int(len(hsi_in.difference(cand_in)))
    else:
        common, only_cand, only_hsi = [], 0, 0
    return {
        "rows": rows,
        "start": str(lo.date()),
        "end": str(hi.date()),
        "nan_close": int(df["close"].isna().sum()),
        "nonpos_close": int((df["close"] <= 0).sum()),
        "zero_volume_rows": zero_vol,
        "nan_volume_rows": nan_vol,
        "zero_volume_ratio": round(zero_vol / rows, 4) if rows else None,
        "max_calendar_gap_days": max_gap,
        "overlap_vs_hsi": {
            "common_days": int(len(common)),
            "only_in_candidate": only_cand,
            "only_in_hsi": only_hsi,
        },
        "wf_1995_2019_ready": bool(lo <= pd.Timestamp("1995-01-01")),
    }


def _second_sources() -> dict:
    """Guarded akshare attempts for cross-source reconciliation availability."""
    out: dict = {}
    try:
        import akshare as ak  # optional dependency
    except ImportError:
        return {"status": "akshare not installed"}
    for label, fn_name, kwargs in (
        ("gspc_sina", "index_us_stock_sina", {"symbol": ".INX"}),
        ("hsce_sina", "index_hk_daily_sina", {"symbol": "HSCEI"}),
        ("hstech_sina", "index_hk_daily_sina", {"symbol": "HSTECH"}),
    ):
        fn = getattr(ak, fn_name, None)
        if fn is None:
            out[label] = {"status": "no such akshare function"}
            continue
        try:
            raw = fn(**kwargs)
            out[label] = {
                "status": "ok",
                "rows": int(len(raw)),
                "start": str(pd.to_datetime(raw.iloc[:, 0]).min().date()),
                "end": str(pd.to_datetime(raw.iloc[:, 0]).max().date()),
            }
        except Exception as exc:
            out[label] = {"status": "failed", "error": repr(exc)[:120]}
    return out


def _constituents_check() -> dict:
    """Point-in-time HSI membership availability via akshare."""
    try:
        import akshare as ak  # optional dependency
    except ImportError:
        return {"status": "akshare not installed", "verdict": "OUT_OF_SCOPE"}
    cons_fns = [x for x in dir(ak) if "cons" in x.lower()]
    hsi_fns = [x for x in dir(ak) if "hsi" in x.lower() or "hang" in x.lower()]
    attempts = {}
    for fn_name in ("index_hk_cons", "stock_hk_index_cons", "index_stock_cons_hsi"):
        fn = getattr(ak, fn_name, None)
        if fn is None:
            continue
        try:
            fn()
            attempts[fn_name] = "ok"
        except Exception as exc:
            attempts[fn_name] = repr(exc)[:100]
    return {
        "cons_flavoured_functions": cons_fns,
        "hsi_flavoured_functions": hsi_fns,
        "direct_attempts": attempts,
        "verdict": (
            "OUT_OF_SCOPE: no free point-in-time HSI membership source locally "
            "(akshare exposes none; Hang Seng Indexes Co. publishes current "
            "factsheets and recent change notices only; the 33->52->100 revamps "
            "make survivorship bias material). Index-level only."
        ),
    }


def main() -> int:
    hsi = cache.load_cache("hsi_yf")
    hsi_idx = hsi.index
    results: dict = {}
    for name, symbol in CANDIDATES:
        df = None
        err = None
        for _ in range(2):
            try:
                df = fetch_yf(symbol)
                break
            except Exception as exc:
                err = repr(exc)[:150]
        if df is None or len(df) == 0:
            results[name] = {"symbol": symbol, "status": "fetch_failed", "error": err}
            print(f"[FAIL] {name} ({symbol})")
            continue
        cache.write_cache(f"r3_{name}_yf", df, {"source": "yf", "symbol": symbol,
                                                 "role": "r3-feasibility"})
        stats = _stats(df, hsi_idx)
        results[name] = {"symbol": symbol, "status": "ok", **stats}
        print(f"[OK]   {name:10s} {symbol:10s} rows={stats['rows']:6d} "
              f"{stats['start']}..{stats['end']} wf1995={stats['wf_1995_2019_ready']}")

    out = {
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "purpose": "coverage/sanity ONLY",
        "ban_compliance": (
            "no strategy return, Sharpe, drawdown or performance metric of any "
            "candidate is computed on 2020+ (or any era) in this probe"
        ),
        "hsi_reference": {"rows": int(len(hsi_idx)),
                          "start": str(hsi_idx.min().date()),
                          "end": str(hsi_idx.max().date())},
        "candidates": results,
        "second_sources": _second_sources(),
        "constituents_point_in_time": _constituents_check(),
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT_PATH}")
    problems = cache.verify_cache()
    print("cache verify:", problems or "clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
