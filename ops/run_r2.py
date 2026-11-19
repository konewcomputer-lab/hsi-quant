"""R2: user-authorized IN-SAMPLE free search (2026-11-19 directive).

Overrides round-1 search discipline FOR THIS ROUND ONLY by explicit user
authorization (r2_spec.authorization). Every result is IN-SAMPLE/unvalidated;
round-1 artifacts are frozen and untouched. Nothing found here modifies the
round-1 conclusion.

Run: uv run python -m ops.run_r2
Writes report/r2-free-search.json (all attempts) + prints winners for cards.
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
    BUCKETS,
    Context,
    build_analysis_frame,
    build_blended_long_leg,
    exit_specs,
)

OUT_PATH = Path(__file__).resolve().parents[1] / "report" / "r2-free-search.json"
M4_JSON = Path(__file__).resolve().parents[1] / "report" / "m4-candidates.json"


def trades_meeting(trades: list[dict], threshold: float = 0.10) -> list[dict]:
    """Reading (a) evidence: trades with net return >= threshold."""
    return [t for t in trades if t["ret"] >= threshold]


def eval_one(ctx: Context, cand: dict, m4: dict, lo: int, hi: int,
             cost: float = 0.001, fee: float = 0.025) -> dict:
    direction = m4["search_space"]["entry_direction"][cand["entry"]]
    trig = ctx.conditions[cand["entry"]]
    for f in cand["filters"]:
        trig = trig & ctx.conditions[f]
    false = pd.Series(False, index=ctx.idx)
    if direction == "long":
        trig_l, trig_s, long_flat = trig, false, True
    else:
        trig_l, trig_s, long_flat = false, trig, False
    exit_trig = ctx.conditions[m4["search_space"]["opposite_exit_pair"][cand["entry"]]]
    ex = cand["exit"]
    r = run_strategy(
        trig_l, trig_s, long_flat,
        exit_rule=ex["exit_rule"], horizon=ex.get("horizon"),
        exec_open=(cand["bucket"] == "S1"),
        long_open=ctx.long_open, long_close=ctx.long_close,
        ref_open=ctx.hsi_open, ref_close=ctx.close,
        exit_trig=exit_trig, atr_pct=ctx.atr_pct,
        trail_k=ex.get("trail_k"), cap_days=ex.get("cap_days"),
        cost_side=cost, short_fee_annual=fee,
        window_start=ctx.idx[lo], window_end=ctx.idx[hi - 1],
    )
    rets = r["factors"][lo:hi] - 1.0
    trades = r["trades"]
    total = float(np.prod(1.0 + rets) - 1.0) if len(rets) else 0.0
    sd = float(np.std(rets, ddof=1)) if len(rets) > 1 else 0.0
    sharpe = float(np.mean(rets) / sd * np.sqrt(TRADING_DAYS)) if sd > 0 else None
    eq = np.cumprod(1.0 + rets) if len(rets) else np.array([1.0])
    peak = np.maximum.accumulate(eq)
    maxdd = float((eq / peak - 1.0).min())
    big = trades_meeting(trades, 0.10)
    return {
        "total_return": total,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "n_trades": len(trades),
        "n_ge10": len(big),
        "reading_a": len(big) >= 2,
        "reading_b": total >= 0.10,
        "trades": trades,
    }


def _compact(cand: dict, direction: str, m: dict) -> dict:
    return {
        "id": "|".join([cand["entry"], cand["bucket"], cand["exit_label"],
                        ",".join(cand["filters"])]),
        "entry": cand["entry"],
        "direction": direction,
        "bucket": cand["bucket"],
        "exit": cand["exit_label"],
        "filters": cand["filters"],
        "total_return": round(m["total_return"], 6),
        "sharpe": None if m["sharpe"] is None else round(m["sharpe"], 4),
        "maxdd": round(m["maxdd"], 6),
        "n_trades": m["n_trades"],
        "n_ge10": m["n_ge10"],
        "reading_a": m["reading_a"],
        "reading_b": m["reading_b"],
    }


def main() -> int:
    r2 = load_named("r2")
    m4 = load_named("m4")
    m3 = load_spec()
    frame = build_analysis_frame(m3)
    long_close, long_open = build_blended_long_leg(frame["close"], frame["hsi_open"], frame["tr"])
    from features.conditions import build_condition
    from features.registry import load_registry

    registry = load_registry()
    conditions, entry_map = {}, {}
    for tier in ("primary", "secondary"):
        for e in registry[tier]:
            conditions[e["id"]] = build_condition(e, frame["close"], frame["high"], frame["low"])
            entry_map[e["id"]] = {**e, "tier": tier}
    ctx = Context(frame["close"], frame["hsi_open"], frame["high"], frame["low"],
                  long_open, long_close, conditions, entry_map, m4)
    idx = ctx.idx
    lo = int(idx.searchsorted(pd.Timestamp("2021-01-01"), "left"))
    hi = len(idx)
    head_lo = int(idx.searchsorted(pd.Timestamp("2023-11-17"), "left"))
    head_hi = int(idx.searchsorted(pd.Timestamp("2026-11-17"), "right"))
    print(f"free-search window: {idx[lo].date()} .. {idx[hi-1].date()} ({hi - lo}d); "
          f"headline slice {idx[head_lo].date()} .. {idx[head_hi-1].date()}")

    width = int(r2["search_space"]["beam_width"])
    entry_ids = [e for e in conditions if entry_map[e]["tier"] == "primary"]
    filter_ids = [e for e in conditions if entry_map[e]["tier"] == "secondary"]

    attempts: list[dict] = []
    beam: dict = {b: [] for b in BUCKETS}
    n_level1 = 0
    for bucket in BUCKETS:
        for entry in entry_ids:
            for label, ex in exit_specs(m4, bucket):
                for f in filter_ids:
                    cand = {"entry": entry, "bucket": bucket, "exit_label": label,
                            "exit": ex, "filters": [f]}
                    m = eval_one(ctx, cand, m4, lo, hi)
                    direction = m4["search_space"]["entry_direction"][entry]
                    rec = _compact(cand, direction, m)
                    attempts.append(rec)
                    beam[bucket].append((cand, rec))
                    n_level1 += 1
    print(f"level-1 (>=1 filter): {n_level1} attempts")

    def _key(cr):
        tot = cr[1]["total_return"]
        return (tot is not None, tot if tot is not None else -1e9)

    for b in BUCKETS:
        beam[b] = sorted(beam[b], key=_key, reverse=True)[:width]
    for level in range(2, int(r2["search_space"]["beam_depth"]) + 1):
        for b in BUCKETS:
            frontier = []
            for cand, _rec in beam[b]:
                for f in filter_ids:
                    if f in cand["filters"]:
                        continue
                    nc = {**cand, "filters": [*cand["filters"], f]}
                    m = eval_one(ctx, nc, m4, lo, hi)
                    rec = _compact(nc, m4["search_space"]["entry_direction"][nc["entry"]], m)
                    attempts.append(rec)
                    frontier.append((nc, rec))
            beam[b] = sorted(frontier, key=_key, reverse=True)[:width]
        print(f"level-{level}: cumulative attempts={len(attempts)}")

    winners = [a for a in attempts if a["reading_a"] or a["reading_b"]]
    print(f"attempts total: {len(attempts)}; reading_a winners: "
          f"{sum(1 for a in attempts if a['reading_a'])}; "
          f"reading_b (total>=10%): {sum(1 for a in attempts if a['reading_b'])}")

    # per-trade evidence + headline slice for every winner (bounded by top-N)
    evidence = []
    for w in sorted(winners, key=lambda a: a["total_return"], reverse=True)[:40]:
        cand = {"entry": w["entry"], "bucket": w["bucket"], "exit_label": w["exit"],
                "exit": dict(exit_specs(m4, w["bucket"]))[w["exit"]], "filters": w["filters"]}
        m = eval_one(ctx, cand, m4, lo, hi)
        mh = eval_one(ctx, cand, m4, head_lo, head_hi)
        evidence.append({
            "id": w["id"],
            "direction": w["direction"],
            "window": {
                "total_return": round(m["total_return"], 6),
                "sharpe": None if m["sharpe"] is None else round(m["sharpe"], 4),
                "maxdd": round(m["maxdd"], 6),
                "n_trades": m["n_trades"], "n_ge10": m["n_ge10"],
            },
            "headline_slice": {
                "total_return": round(mh["total_return"], 6),
                "maxdd": round(mh["maxdd"], 6),
                "n_trades": mh["n_trades"], "n_ge10": mh["n_ge10"],
            },
            "trades": [
                {k: t[k] for k in ("dir", "entry_date", "exit_date", "reason",
                                    "truncated", "ret")}
                for t in m["trades"]
            ],
            "ge10_trades": [
                {k: t[k] for k in ("dir", "entry_date", "exit_date", "reason", "ret")}
                for t in trades_meeting(m["trades"], 0.10)
            ],
        })

    out = {
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "spec_version": r2["version"],
        "authorization_quote": r2["authorization"]["user_directive_quote"],
        "label": "IN-SAMPLE / UNVALIDATED - user-authorized free search, this round only",
        "window": [str(idx[lo].date()), str(idx[hi - 1].date())],
        "headline_slice": [str(idx[head_lo].date()), str(idx[head_hi - 1].date())],
        "beam": {"width": width, "depth": int(r2["search_space"]["beam_depth"])},
        "attempts_total": len(attempts),
        "reading_a_count": sum(1 for a in attempts if a["reading_a"]),
        "reading_b_count": sum(1 for a in attempts if a["reading_b"]),
        "attempts": attempts,
        "winner_evidence": evidence,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT_PATH}")
    for e in evidence[:15]:
        w = e["window"]
        print(f"  {e['id']}  tot={w['total_return']:+.2%} n={w['n_trades']} "
              f"ge10={w['n_ge10']} head={e['headline_slice']['total_return']:+.2%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
