"""R2c: re-test the R2 qualifying universe on the 3y headline slice (user order).

Run: uv run python -m ops.run_r2c
v1.1.0 (Qoder final order, user MC-confirmed): new effective-strategy gate;
NO auto-implementation; daily_signal restored to R3-only; the shadow config
is removed. This script is the candidate-list generator for user selection.

IN-SAMPLE CONSISTENCY CHECK ONLY (r2c_spec.label): the 3y slice sits INSIDE the
R2 5y search window - this is not OOS and nothing here may be packaged as edge.
"""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from backtest.engine import TRADING_DAYS, run_strategy
from research.spec import load_named, load_spec
from research.walk_forward import (
    Context,
    build_analysis_frame,
    build_blended_long_leg,
    exit_from_label,
)

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "report" / "r2c-3yr-consistency.json"


def eval_window(ctx: Context, cand: dict, m4: dict, lo: int, hi: int) -> dict:
    direction = m4["search_space"]["entry_direction"][cand["entry"]]
    trig = ctx.conditions[cand["entry"]]
    for f in cand["filters"]:
        trig = trig & ctx.conditions[f]
    false = pd.Series(False, index=ctx.idx)
    if direction == "long":
        trig_l, trig_s, long_flat = trig, false, True
    else:
        trig_l, trig_s, long_flat = false, trig, False
    pair = m4["search_space"]["opposite_exit_pair"].get(cand["entry"])
    exit_trig = ctx.conditions[pair] if pair is not None else false
    ex = cand["exit"]
    r = run_strategy(
        trig_l, trig_s, long_flat,
        exit_rule=ex["exit_rule"], horizon=ex.get("horizon"),
        exec_open=(cand["bucket"] == "S1"),
        long_open=ctx.long_open, long_close=ctx.long_close,
        ref_open=ctx.hsi_open, ref_close=ctx.close,
        exit_trig=exit_trig, atr_pct=ctx.atr_pct,
        trail_k=ex.get("trail_k"), cap_days=ex.get("cap_days"),
        cost_side=0.001, short_fee_annual=0.025,
        window_start=ctx.idx[lo], window_end=ctx.idx[hi - 1],
    )
    rets = r["factors"][lo:hi] - 1.0
    trades = r["trades"]
    total = float(np.prod(1.0 + rets) - 1.0)
    sd = float(np.std(rets, ddof=1)) if len(rets) > 1 else 0.0
    sharpe = float(np.mean(rets) / sd * np.sqrt(TRADING_DAYS)) if sd > 0 else None
    eq = np.cumprod(1.0 + rets)
    peak = np.maximum.accumulate(eq)
    maxdd = float((eq / peak - 1.0).min())
    rets_list = [t["ret"] for t in trades]
    wins = sum(1 for x in rets_list if x > 0)
    losses = sum(1 for x in rets_list if x <= 0)
    max_single_loss = min(rets_list) if rets_list else 0.0
    ge10 = [t for t in trades if t["ret"] >= 0.10]
    return {
        "total_return": round(total, 6),
        "sharpe": None if sharpe is None else round(sharpe, 4),
        "maxdd": round(maxdd, 6),
        "n_trades": len(trades),
        "n_ge10": len(ge10),
        "wins": wins,
        "losses": losses,
        "max_single_loss": round(max_single_loss, 6),
        "trades": trades,
    }


def main() -> int:
    spec = load_named("r2c")
    m4 = load_named("m4")
    m3 = load_spec()
    r2 = json.loads((ROOT / "report" / "r2-free-search.json").read_text(encoding="utf-8"))
    union = [a for a in r2["attempts"] if a["reading_a"] or a["reading_b"]]
    print(f"R2 qualifying union: {len(union)} combos")

    from data import cache as data_cache
    from features.cross_conditions import align_series, build_any
    from features.registry import load_registry

    frame = build_analysis_frame(m3)
    close = frame["close"]
    long_close, long_open = build_blended_long_leg(close, frame["hsi_open"], frame["tr"])
    frames = {
        "hsi_close": close, "hsi_open": frame["hsi_open"],
        "hsi_high": frame["high"], "hsi_low": frame["low"],
    }
    for name in ("r3_gspc_yf", "r3_vix_yf", "r3_tnx_yf", "r3_dxy_yf", "r3_n225_yf"):
        frames[name] = align_series(data_cache.load_cache(name)["close"], close.index, shift=True)
    frames["r3_hsce_yf"] = align_series(
        data_cache.load_cache("r3_hsce_yf")["close"], close.index, shift=False
    )
    registry = load_registry()
    conditions, entry_map = {}, {}
    for tier in ("primary", "secondary"):
        for e in registry[tier]:
            conditions[e["id"]] = build_any(e, frames)
            entry_map[e["id"]] = {**e, "tier": tier}
    ctx = Context(close, frame["hsi_open"], frame["high"], frame["low"],
                  long_open, long_close, conditions, entry_map, m4)
    lo = int(ctx.idx.searchsorted(pd.Timestamp("2023-11-17"), "left"))
    hi = int(ctx.idx.searchsorted(pd.Timestamp("2026-11-17"), "right"))
    print(f"3y slice: {ctx.idx[lo].date()} .. {ctx.idx[hi-1].date()} ({hi - lo}d)")

    rows: list[dict] = []
    for a in union:
        cand = {
            "entry": a["entry"], "bucket": a["bucket"], "exit_label": a["exit"],
            "exit": exit_from_label(a["exit"], a["bucket"], m4), "filters": a["filters"],
        }
        w3 = eval_window(ctx, cand, m4, lo, hi)
        # ---- new effective-strategy gate (r2c_spec v1.1.0) ----
        new_gate_pass = bool(
            w3["n_ge10"] >= 3
            and w3["max_single_loss"] > -0.15   # no single loss < -15%
            and w3["wins"] >= w3["losses"]
        )
        ge4_tier = bool(w3["n_ge10"] >= 4)
        maxdd15_alt = bool(w3["maxdd"] >= -0.15)  # alternative reading (not the gate)
        ok_a3 = w3["n_ge10"] >= 2   # old reading_a reference
        ok_b3 = w3["total_return"] >= 0.10   # old reading_b reference
        both_a = a["reading_a"] and ok_a3
        both_b = a["reading_b"] and ok_b3

        trades_evidence = [
            {k: t[k] for k in ("dir", "entry_date", "exit_date", "reason",
                                "truncated", "ret")}
            for t in w3["trades"]
        ]
        row = {
            "id": a["id"], "entry": a["entry"], "direction": a["direction"],
            "bucket": a["bucket"], "exit": a["exit"], "filters": a["filters"],
            "y5": {"reading_a": a["reading_a"], "reading_b": a["reading_b"],
                   "total_return": a["total_return"], "n_trades": a["n_trades"],
                   "n_ge10": a["n_ge10"]},
            "y3": {k: w3[k] for k in ("total_return", "sharpe", "maxdd",
                                      "n_trades", "n_ge10", "wins", "losses",
                                      "max_single_loss")},
            # old readings (reference only)
            "ok_a_3y": ok_a3, "ok_b_3y": ok_b3,
            "both_ok": bool(both_a or both_b),
            "tier3": bool((a["reading_a"] or a["reading_b"]) and w3["n_ge10"] >= 3),
            "tier4": ge4_tier,
            # new gate (governs)
            "new_gate_pass": new_gate_pass,
            "ge4_tier": ge4_tier,
            "maxDD15_alt_pass": maxdd15_alt,
            "y3_trades": trades_evidence,
        }
        rows.append(row)

    effective = [r for r in rows if r["new_gate_pass"]]
    print(f"effective (new gate): {len(effective)} / {len(union)}")
    print(f"  ge4_tier: {sum(1 for r in rows if r['ge4_tier'])}")
    print(f"  maxDD15_alt (all): {sum(1 for r in rows if r['maxDD15_alt_pass'])}")

    # canonicalized rankings (entry + frozenset(filters))
    best = {}
    for r in effective:
        key = (r["entry"], frozenset(r["filters"]))
        if key not in best or r["y3"]["n_ge10"] > best[key]["y3"]["n_ge10"]:
            best[key] = r
    ranked = sorted(
        best.values(),
        key=lambda r: (r["y3"]["n_ge10"], r["y3"]["total_return"]),
        reverse=True,
    )
    print("top canonical effective strategies:")
    for i, r in enumerate(ranked[:20]):
        ge4 = " [>=4]" if r["ge4_tier"] else ""
        print(f"  {i+1:2d}. {r['id']}  n_ge10={r['y3']['n_ge10']} "
              f"3y_tot={r['y3']['total_return']:+.2%} "
              f"maxloss={r['y3']['max_single_loss']:+.2%} "
              f"w/l={r['y3']['wins']}/{r['y3']['losses']} "
              f"dd={r['y3']['maxdd']:+.2%}{ge4}")

    out = {
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "spec_version": spec["version"],
        "label": spec["label"],
        "user_mc_quote": spec["authorization"]["user_directive_quote_mc"],
        "window_3y": [str(ctx.idx[lo].date()), str(ctx.idx[hi - 1].date())],
        "universe_size": len(union),
        "counts": {
            "new_gate_pass": len(effective),
            "ge4_tier": sum(1 for r in rows if r["ge4_tier"]),
            "both_ok": sum(1 for r in rows if r["both_ok"]),   # old reference
            "tier3": sum(1 for r in rows if r["tier3"]),       # old reference
            "tier4": sum(1 for r in rows if r["tier4"]),       # old reference
        },
        "ranking_rule": "n_ge10 desc; ties by 3y total return desc (user: 越多越好)",
        "combos": rows,
        "effective_ranked_canonical": [
            {
                "rank": i + 1, "id": r["id"], "entry": r["entry"],
                "direction": r["direction"], "bucket": r["bucket"],
                "exit": r["exit"], "filters": r["filters"],
                "n_ge10": r["y3"]["n_ge10"], "total_3y": r["y3"]["total_return"],
                "maxdd": r["y3"]["maxdd"],
                "max_single_loss": r["y3"]["max_single_loss"],
                "wins": r["y3"]["wins"], "losses": r["y3"]["losses"],
                "ge4_tier": r["ge4_tier"], "maxdd15_alt": r["maxDD15_alt_pass"],
                "y3_trades": r["y3_trades"],
            }
            for i, r in enumerate(ranked[:60])
        ],
        "selection_note": (
            "user picks candidates one by one (你報俾我逐個揀); "
            "no shadow track implemented until a selection order"
        ),
    }
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
