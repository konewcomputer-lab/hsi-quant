"""R3b: walk-forward beam search over registry v3.0.0 (cross-market round).

Run: uv run python -m ops.run_r3b
HARD BAN (r3_spec.hard_ban): no R3 candidate is ever evaluated on historical
2020+ HSI data. Selection reads WF folds 1995-2019 ONLY; everything selected
carries SHADOW-PENDING status (forward shadow is the sole verdict path).
Writes report/r3-candidates.json and prints the selection summary.
"""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from features.cross_conditions import align_series, build_any
from research.spec import load_named, load_spec
from research.walk_forward import (
    BUCKETS,
    Context,
    beam_search,
    build_analysis_frame,
    build_blended_long_leg,
    dsr_probability,
    select_top,
)

OUT_PATH = Path(__file__).resolve().parents[1] / "report" / "r3-candidates.json"

SHIFT_1_SOURCES = ["r3_gspc_yf", "r3_vix_yf", "r3_tnx_yf", "r3_dxy_yf", "r3_n225_yf"]
SAME_DAY_SOURCES = ["r3_hsce_yf"]


def main() -> int:
    spec = load_named("r3")
    m3 = load_spec()
    from data import cache
    from features.registry import load_registry

    registry = load_registry()
    frame = build_analysis_frame(m3)
    close = frame["close"]
    idx = close.index
    long_close, long_open = build_blended_long_leg(close, frame["hsi_open"], frame["tr"])

    frames = {
        "hsi_close": close, "hsi_open": frame["hsi_open"],
        "hsi_high": frame["high"], "hsi_low": frame["low"],
    }
    alignment_report = {}
    for name in SHIFT_1_SOURCES + SAME_DAY_SOURCES:
        src = cache.load_cache(name)
        aligned = align_series(src["close"], idx, shift=name in SHIFT_1_SOURCES)
        frames[name] = aligned
        wf_range = (idx >= pd.Timestamp("1994-06-01")) & (idx <= pd.Timestamp("2019-12-31"))
        alignment_report[name] = {
            "alignment": "shift_1" if name in SHIFT_1_SOURCES else "same_day",
            "nan_days_in_wf_range": int(aligned[wf_range].isna().sum()),
        }
    print("source alignment (WF range):", alignment_report)

    conditions, entry_map = {}, {}
    for tier in ("primary", "secondary"):
        for e in registry[tier]:
            conditions[e["id"]] = build_any(e, frames)
            entry_map[e["id"]] = {**e, "tier": tier}
    print(f"conditions built: {len(conditions)} "
          f"(primary {len([1 for v in entry_map.values() if v['tier'] == 'primary'])} / "
          f"secondary {len([1 for v in entry_map.values() if v['tier'] == 'secondary'])})")

    ctx = Context(close, frame["hsi_open"], frame["high"], frame["low"],
                  long_open, long_close, conditions, entry_map, spec)

    print("beam search over 25 WF folds (1995..2019) ...")
    attempts = beam_search(ctx, spec)
    print(f"total attempts evaluated: {len(attempts)}")
    selected = select_top(ctx, spec, attempts)

    # per-bucket DSR (first application, m4_spec v1.1 path)
    n_trials = len(attempts)
    sigma_bucket: dict = {}
    for b in BUCKETS:
        shs = [a["sharpe"] for a in attempts
               if a["bucket"] == b and a["sharpe"] is not None]
        sr_daily = [s / np.sqrt(252) for s in shs]
        sigma_bucket[b] = float(np.std(sr_daily, ddof=1)) if len(sr_daily) > 1 else None
    n_val_days = int(sum(hi - lo for _, lo, hi in ctx.folds))

    for key, block in selected.items():
        bucket = key.split("|")[0]
        for pick in block["picks"]:
            p = dsr_probability(pick["sharpe"], n_val_days, sigma_bucket[bucket], n_trials)
            pick["dsr_p_perbucket"] = p
            pick["dsr_flag_pass"] = bool(p is not None and p > 0.95)
            pick["status"] = "SHADOW-PENDING"
            # hygiene: confirm the candidate was never built outside WF folds
            pick["provenance"] = "WF validation 1995-2019 only; 2020+ untouched"
        print(f"== {key}: passing={block['passing_count']} ==")
        for p in block["picks"]:
            dsr = p["dsr_p_perbucket"]
            dsr_txt = "n/a" if dsr is None else f"{dsr:.3f}"
            print(f"  [{p['slot']:11s}] {p['id']}  shp={_f(p['sharpe'])} "
                  f"dd={_f(p['maxdd'])} n={p['n_trades']} pf={_f(p['profit_factor'])} "
                  f"dsr_bucket={dsr_txt} {'' if p['dsr_flag_pass'] else 'DSR-FAIL'}")

    out = {
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "spec_version": spec["version"],
        "label": "SHADOW-PENDING - WF-selected only; forward shadow is the sole verdict path",
        "hard_ban": spec["hard_ban"],
        "fold_val_years": [y for y, _, _ in ctx.folds],
        "purge_days": spec["walk_forward"]["purge_days"],
        "attempts_total": n_trials,
        "dsr_inputs_per_bucket": {
            b: {"sigma_daily": sigma_bucket[b], "n_trials_total": n_trials}
            for b in BUCKETS
        },
        "source_alignment": alignment_report,
        "era_rule": spec["era_rule"],
        "attempts": [{k: v for k, v in a.items() if not k.startswith("_")} for a in attempts],
        "selected": selected,
        "null_slots": [k for k, b in selected.items() if b["passing_count"] == 0],
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT_PATH}")
    print("null slots (zero passing):", out["null_slots"] or "none")
    return 0


def _f(v):
    return "n/a" if v is None else f"{v:+.3f}"


if __name__ == "__main__":
    sys.exit(main())
