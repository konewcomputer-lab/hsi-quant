"""M4 runner: beam search + walk-forward selection. Test window 2020+ is NEVER read.

Run: uv run python -m ops.run_m4
Writes report/m4-candidates.json and prints the per-bucket x mode selection
summary. If no candidate passes constraints, slots are labelled nulls plus the
descriptive best - never force-fit (order point 4).
"""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from data import cache
from features.conditions import build_condition
from features.registry import load_registry
from research import event_study
from research.spec import load_named, load_spec
from research.walk_forward import (
    Context,
    beam_search,
    build_blended_long_leg,
    dsr_inputs,
    dsr_probability,
    run_batteries,
    select_top,
)

OUT_PATH = Path(__file__).resolve().parents[1] / "report" / "m4-candidates.json"


def main() -> int:
    spec = load_named("m4")
    m3_spec = load_spec()  # shared sample discipline (partial-bar cutoff, locked)
    registry = load_registry()
    hsi = cache.load_cache("hsi_yf")
    ak = cache.load_cache("hsi_ak")
    tr = cache.load_cache("tr2800_yf")

    close, gate_rows = event_study.gated_close(
        hsi["close"], ak["close"], gate_bp=50.0, log_path=event_study.GATE_LOG_PATH
    )
    cutoff = pd.Timestamp(m3_spec["sample"]["partial_bar_cutoff"])
    close = close[close.index < cutoff]
    high = hsi["high"][hsi.index < cutoff]
    low = hsi["low"][hsi.index < cutoff]
    hsi_open = hsi["open"][hsi.index < cutoff]
    print(f"analysis series: {close.index.min().date()} .. {close.index.max().date()} "
          f"({len(close)} days); gate replacements: {len(gate_rows)}")

    # blended long leg (m4_spec: 2800.HK where available 2008+, index proxy before);
    # opens rescaled onto the adjusted-close scale (see build_blended_long_leg)
    long_close, long_open = build_blended_long_leg(close, hsi_open, tr)

    conditions = {}
    entry_map = {}
    for tier in ("primary", "secondary"):
        for e in registry[tier]:
            conditions[e["id"]] = build_condition(e, close, high, low)
            entry_map[e["id"]] = {**e, "tier": tier}

    ctx = Context(close, hsi_open, high, low, long_open, long_close,
                  conditions, entry_map, spec)

    print("beam search over 25 WF folds (1995..2019) ...")
    attempts = beam_search(ctx, spec)
    print(f"total attempts evaluated: {len(attempts)}")

    selected = select_top(ctx, spec, attempts)
    dsr_in = dsr_inputs(attempts)
    n_val_days = int(sum(hi - lo for _, lo, hi in ctx.folds))
    for key, block in selected.items():
        for pick in block["picks"]:
            pick["dsr_p"] = dsr_probability(
                pick["sharpe"], n_val_days, dsr_in["sigma_daily"], dsr_in["n_trials"]
            )
            pick["dsr_flag_pass"] = bool(pick["dsr_p"] is not None and pick["dsr_p"] > 0.95)
            pick["battery"] = run_batteries(ctx, pick, registry, spec)
        print(f"== {key}: passing={block['passing_count']} ==")
        for p in block["picks"]:
            dsr = p["dsr_p"]
            dsr_txt = "n/a" if dsr is None else f"{dsr:.3f}"
            print(
                f"  [{p['slot']:11s}] {p['id']}  shp={_fmt(p['sharpe'])} "
                f"dd={_fmt(p['maxdd'])} n={p['n_trades']} pf={_fmt(p['profit_factor'])} "
                f"dsr={dsr_txt} fails={p.get('constraint_fails')}"
            )

    out = {
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "spec_version": spec["version"],
        "fold_val_years": [y for y, _, _ in ctx.folds],
        "purge_days": spec["walk_forward"]["purge_days"],
        "attempts_total": len(attempts),
        "dsr_inputs": dsr_in,
        "protections": spec["protections"],
        "gate_replacements": gate_rows,
        "attempts": [{k: v for k, v in a.items() if not k.startswith("_")} for a in attempts],
        "selected": selected,
        "null_slots": [k for k, b in selected.items() if b["passing_count"] == 0],
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT_PATH}")
    print("null slots (zero passing):", out["null_slots"] or "none")
    return 0


def _fmt(v):
    return "n/a" if v is None else f"{v:+.3f}"


if __name__ == "__main__":
    sys.exit(main())
