"""FINAL EVALUATION - the single run that consumes the test window (test-once).

Run: uv run python -m ops.run_final_eval
Evaluates the 12 M4 picks (L flagged top-3 + S1/S2/S3 descriptive top-3) and
dual benchmarks on test 2020+ full and the 3y headline slice. Results land in
report/final-eval.json and the strategy cards AS-IS: no re-search, no iteration,
no gate relaxation (m5_spec.final_evaluation).
"""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from features.conditions import build_condition
from features.registry import load_registry
from research.spec import load_named, load_spec
from research.walk_forward import (
    Context,
    _cand_from_public,
    build_analysis_frame,
    build_blended_long_leg,
    evaluate_candidate,
)

OUT_PATH = Path(__file__).resolve().parents[1] / "report" / "final-eval.json"


def load_picks() -> tuple[list[dict], dict]:
    d = json.loads(
        (Path(__file__).resolve().parents[1] / "report" / "m4-candidates.json").read_text(
            encoding="utf-8"
        )
    )
    picks: list[dict] = []
    for bucket in ("S1", "S2", "S3", "L"):
        for p in d["selected"][f"{bucket}|long_flat"]["picks"]:
            picks.append({**p, "bucket_key": bucket})
    return picks, d


def main() -> int:
    m5 = load_named("m5")
    m4 = load_named("m4")
    m3 = load_spec()
    frame = build_analysis_frame(m3)
    close = frame["close"]
    long_close, long_open = build_blended_long_leg(close, frame["hsi_open"], frame["tr"])

    registry = load_registry()
    conditions, entry_map = {}, {}
    for tier in ("primary", "secondary"):
        for e in registry[tier]:
            conditions[e["id"]] = build_condition(e, close, frame["high"], frame["low"])
            entry_map[e["id"]] = {**e, "tier": tier}
    ctx = Context(close, frame["hsi_open"], frame["high"], frame["low"],
                  long_open, long_close, conditions, entry_map, m4)
    idx = ctx.idx

    test_lo = int(idx.searchsorted(pd.Timestamp("2020-01-01"), "left"))
    test_hi = len(idx)
    head_start = m5["final_evaluation"]["windows"]["headline_3y"].split("..")[0]
    head_lo = int(idx.searchsorted(pd.Timestamp(head_start), "left"))
    head_hi = int(idx.searchsorted(pd.Timestamp("2026-11-17"), "right"))
    folds = [("test_full", test_lo, test_hi), ("headline_3y", head_lo, head_hi)]
    print(f"windows: test_full {idx[test_lo].date()}..{idx[test_hi-1].date()} "
          f"({test_hi - test_lo}d); headline_3y {idx[head_lo].date()}.."
          f"{idx[head_hi-1].date()} ({head_hi - head_lo}d)")

    picks, m4json = load_picks()
    print(f"candidates: {len(picks)} (single run, results as-is)")

    out_picks = []
    for p in picks:
        cand = _cand_from_public(p, m4)
        res = {}
        for label, lo, hi in folds:
            m = evaluate_candidate(ctx, cand, folds=[(label, lo, hi)])
            keep = ("sharpe", "total_return", "maxdd", "n_trades", "n_long", "n_short",
                    "n_truncated", "win_rate", "profit_factor", "exposure")
            res[label] = {k: (round(v, 6) if isinstance(v, float) else v)
                         for k, v in m.items() if k in keep}
        rec = {
            "id": p["id"], "bucket": p["bucket_key"], "slot": p["slot"],
            "wf_val_sharpe": p["sharpe"], "wf_val_maxdd": p["maxdd"],
            "wf_val_n_trades": p["n_trades"], "dsr_p_wf": p["dsr_p"],
            "constraint_fails": p.get("constraint_fails", []),
            "test_full": res["test_full"], "headline_3y": res["headline_3y"],
        }
        out_picks.append(rec)
        tf, hl = res["test_full"], res["headline_3y"]
        print(f"  {p['id']}")
        print(f"    test_full: tot={_f(tf['total_return'])} shp={_f(tf['sharpe'])} "
              f"dd={_f(tf['maxdd'])} n={tf['n_trades']} pf={_f(tf['profit_factor'])}")
        print(f"    headline3y: tot={_f(hl['total_return'])} shp={_f(hl['sharpe'])} "
              f"dd={_f(hl['maxdd'])} n={hl['n_trades']}")

    benchmarks = {}
    for wname, lo, hi in folds:
        for bname, series in (("hsi_buyhold", close), ("tr2800_adj_buyhold", long_close)):
            seg = series.iloc[lo:hi]
            r = seg.pct_change().dropna().to_numpy()
            eq = np.cumprod(1.0 + r)
            mu, sd = float(np.mean(r)), float(np.std(r, ddof=1))
            peak = np.maximum.accumulate(eq)
            benchmarks[f"{bname}|{wname}"] = {
                "total_return": round(float(eq[-1] - 1.0), 6),
                "sharpe": round(mu / sd * np.sqrt(252), 4),
                "maxdd": round(float((eq / peak - 1.0).min()), 6),
                "window_days": int(len(r)),
            }
    print("== benchmarks ==")
    for k, v in benchmarks.items():
        print(f"  {k}: tot={_f(v['total_return'])} shp={_f(v['sharpe'])} dd={_f(v['maxdd'])}")

    out = {
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "test_once_consumed": True,
        "spec_version": m5["version"],
        "windows": {
            "test_full": [str(idx[test_lo].date()), str(idx[test_hi - 1].date())],
            "headline_3y": [str(idx[head_lo].date()), str(idx[head_hi - 1].date())],
        },
        "dsr_inputs_m4": m4json.get("dsr_inputs"),
        "candidates": out_picks,
        "benchmarks": benchmarks,
        "notes": [
            "single run per m5_spec; no re-search, no iteration, no gate relaxation",
            "no short candidate exists in any top-3, so the short-fee anchor is unexercised",
            "L candidates stay DSR-FLAGGED regardless of test outcome (no promotion on offer)",
        ],
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT_PATH}")
    return 0


def _f(v):
    return "n/a" if v is None else f"{v:+.4f}"


if __name__ == "__main__":
    sys.exit(main())
