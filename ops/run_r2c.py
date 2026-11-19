"""R2c: re-test the R2 qualifying universe on the 3y headline slice (user order).

Run: uv run python -m ops.run_r2c
IN-SAMPLE CONSISTENCY CHECK ONLY (r2c_spec.label): the 3y slice sits INSIDE the
R2 5y search window - this is not OOS and nothing here may be packaged as edge.
Writes report/r2c-3yr-consistency.json; if the conditional-track trigger fires
(tier3 non-empty), it also writes report/r2c-shadow-config.json for the separate
'R2c user-directed' shadow track (implemented in ops/daily_signal.py).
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
TRACK_CONFIG_PATH = ROOT / "report" / "r2c-shadow-config.json"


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
    ge10 = [t for t in trades if t["ret"] >= 0.10]
    return {
        "total_return": round(total, 6),
        "sharpe": None if sharpe is None else round(sharpe, 4),
        "maxdd": round(maxdd, 6),
        "n_trades": len(trades),
        "n_ge10": len(ge10),
        "trades": trades,
    }


def main() -> int:
    spec = load_named("r2c")
    m4 = load_named("m4")
    m3 = load_spec()
    r2 = json.loads((ROOT / "report" / "r2-free-search.json").read_text(encoding="utf-8"))
    union = [a for a in r2["attempts"] if a["reading_a"] or a["reading_b"]]
    print(f"R2 qualifying union: {len(union)} combos "
          f"(a={r2['reading_a_count']}, b={r2['reading_b_count']})")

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
    evidence: list[dict] = []
    for a in union:
        cand = {
            "entry": a["entry"], "bucket": a["bucket"], "exit_label": a["exit"],
            "exit": exit_from_label(a["exit"], a["bucket"], m4), "filters": a["filters"],
        }
        w3 = eval_window(ctx, cand, m4, lo, hi)
        ok_a3 = w3["n_ge10"] >= 2
        ok_b3 = w3["total_return"] >= 0.10
        both_a = a["reading_a"] and ok_a3
        both_b = a["reading_b"] and ok_b3
        row = {
            "id": a["id"], "entry": a["entry"], "direction": a["direction"],
            "bucket": a["bucket"], "exit": a["exit"], "filters": a["filters"],
            "y5": {"reading_a": a["reading_a"], "reading_b": a["reading_b"],
                   "total_return": a["total_return"], "n_trades": a["n_trades"],
                   "n_ge10": a["n_ge10"]},
            "y3": {k: w3[k] for k in ("total_return", "sharpe", "maxdd",
                                      "n_trades", "n_ge10")},
            "ok_a_3y": ok_a3, "ok_b_3y": ok_b3,
            "both_ok": bool(both_a or both_b),
            "tier3": bool((a["reading_a"] or a["reading_b"]) and w3["n_ge10"] >= 3),
            "tier4": bool((a["reading_a"] or a["reading_b"]) and w3["n_ge10"] >= 4),
        }
        rows.append(row)
        if row["both_ok"]:
            evidence.append({
                "id": a["id"],
                "y3_trades": [
                    {k: t[k] for k in ("dir", "entry_date", "exit_date", "reason",
                                       "truncated", "ret")}
                    for t in w3["trades"]
                ],
            })

    both = [r for r in rows if r["both_ok"]]
    t3 = [r for r in rows if r["tier3"]]
    t4 = [r for r in rows if r["tier4"]]
    print(f"both_ok: {len(both)} / {len(union)}; tier3: {len(t3)}; tier4: {len(t4)}")

    # canonicalized rankings (entry + frozenset(filters)) for readability
    best = {}
    for r in both:
        key = (r["entry"], frozenset(r["filters"]))
        if key not in best or r["y3"]["n_ge10"] > best[key]["y3"]["n_ge10"]:
            best[key] = r
    ranked = sorted(best.values(),
                    key=lambda r: (r["y3"]["n_ge10"], r["y3"]["total_return"]),
                    reverse=True)
    print("top canonical both_ok:")
    for r in ranked[:10]:
        print(f"  {r['id']}  3y_ge10={r['y3']['n_ge10']} 3y_tot={r['y3']['total_return']:+.2%} "
              f"5y_tot={r['y5']['total_return']:+.2%}")

    # conditional track (pre-authorized by the user directive)
    track_written = False
    if t3:
        tbest = {}
        for r in t3:
            key = (r["entry"], frozenset(r["filters"]))
            if key not in tbest or r["y3"]["n_ge10"] > tbest[key]["y3"]["n_ge10"]:
                tbest[key] = r
        tranked = sorted(tbest.values(),
                         key=lambda r: (r["y3"]["n_ge10"], r["y3"]["total_return"]),
                         reverse=True)[:3]
        track_config = {
            "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
            "track": "R2c user-directed (IN-SAMPLE; user directive 2026-11-19)",
            "user_directive_quote": spec["authorization"]["user_directive_quote"],
            "user_directive_quote_2": spec["authorization"]["user_directive_quote_2"],
            "label": spec["label"],
            "universe_source": "report/r2c-3yr-consistency.json tier3, canonicalized",
            "source_commit_hash": _git_head(),
            "candidate_ids": [r["id"] for r in tranked],
            "candidates": [
                {
                    "id": r["id"], "entry": r["entry"], "bucket": r["bucket"],
                    "exit": r["exit"], "filters": r["filters"], "direction": r["direction"],
                    "sharpe": r["y3"]["sharpe"], "maxdd": r["y3"]["maxdd"],
                    "n_trades": r["y3"]["n_trades"], "n_ge10_3y": r["y3"]["n_ge10"],
                    "total_return_3y": r["y3"]["total_return"],
                    "wf_dsr": None,  # not applicable: IN-SAMPLE track by user directive
                    "constraint_fails": [], "slot": "user_directed",
                }
                for r in tranked
            ],
            "kill_switch": {
                "source": "m5_spec.daily_signal.kill_switch (unchanged)",
                "consecutive_losing_trades": 5,
                "rolling_maxdd_breach": "candidate 3y maxdd * 1.5",
                "restart": "manual_only_qoder_review",
            },
            "status": "IN-SAMPLE-SHADOW-PENDING",
            "shadow_start": "2026-11-20",  # operationally aligned with the R3 track cron
            "ruling": ("no promotion path is defined for this track; any ruling "
                       "is a Qoder order"),
            "log": {
                "path": "report/r2c-shadow-log.jsonl",
                "policy": "append-only; one record per trading day; same-date reruns skipped",
            },
            "live_trading": "not_authorized - shadow only",
            "separation": ("independent from the R3 shadow universe "
                           "(report/shadow-config.json); never merged"),
        }
        TRACK_CONFIG_PATH.write_text(
            json.dumps(track_config, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        track_written = True
        print(f"wrote {TRACK_CONFIG_PATH.name} (tier3 track, {len(tranked)} candidates)")
    else:
        print("tier3 EMPTY: conditional track NOT implemented (per spec zero-case)")

    out = {
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "spec_version": spec["version"],
        "label": spec["label"],
        "user_directive_quote": spec["authorization"]["user_directive_quote"],
        "window_3y": [str(ctx.idx[lo].date()), str(ctx.idx[hi - 1].date())],
        "universe_size": len(union),
        "counts": {"both_ok": len(both), "tier3": len(t3), "tier4": len(t4)},
        "track_written": track_written,
        "combos": rows,
        "evidence_both_ok": evidence,
    }
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT_PATH}")
    return 0


def _git_head() -> str:
    import shutil
    import subprocess

    git = shutil.which("git") or str(Path.home() / "AppData/Local/Programs/Git/cmd/git.exe")
    o = subprocess.run([git, "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    return o.stdout.strip()


if __name__ == "__main__":
    sys.exit(main())
