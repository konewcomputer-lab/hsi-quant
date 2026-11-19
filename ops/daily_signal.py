"""Daily shadow signal (DRY-RUN ONLY) for the L flagged candidates.

Executive conclusion of the round: NO deployable strategy. This script shadows
the L flagged top-3 so kill-switch behaviour is observable from day one; it
publishes nothing tradeable (m5_spec.daily_signal, pre-registered).

Run: uv run python -m ops.daily_signal [--no-refresh] [--out PATH]
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from backtest.engine import run_strategy
from research.spec import load_named, load_spec
from research.walk_forward import (
    Context,
    _cand_from_public,
    build_analysis_frame,
    build_blended_long_leg,
)

DEFAULT_OUT = Path(__file__).resolve().parents[1] / "report" / "signal-dryrun.json"


def consecutive_losing_trades(trades: list[dict]) -> int:
    n = 0
    for t in reversed(trades):
        if t["ret"] < 0:
            n += 1
        else:
            break
    return n


def window_maxdd(factors: np.ndarray) -> float:
    if len(factors) == 0:
        return 0.0
    eq = np.cumprod(factors)
    peak = np.maximum.accumulate(eq)
    return float((eq / peak - 1.0).min())


def refresh_data() -> list[str]:
    from data import cache as data_cache
    from ops import update_data

    rc = update_data.main()
    if rc != 0:
        return ["update_data reported failures"]
    problems = data_cache.verify_cache()
    return list(problems)


def build_context(m4: dict, m3: dict) -> Context:
    from data import cache as data_cache
    from features.cross_conditions import align_series, build_any
    from features.registry import load_registry

    frame = build_analysis_frame(m3)
    long_close, long_open = build_blended_long_leg(frame["close"], frame["hsi_open"], frame["tr"])
    frames = {
        "hsi_close": frame["close"], "hsi_open": frame["hsi_open"],
        "hsi_high": frame["high"], "hsi_low": frame["low"],
    }
    for name in ("r3_gspc_yf", "r3_vix_yf", "r3_tnx_yf", "r3_dxy_yf", "r3_n225_yf"):
        frames[name] = align_series(
            data_cache.load_cache(name)["close"], frame["close"].index, shift=True
        )
    frames["r3_hsce_yf"] = align_series(
        data_cache.load_cache("r3_hsce_yf")["close"], frame["close"].index, shift=False
    )
    registry = load_registry()
    conditions, entry_map = {}, {}
    for tier in ("primary", "secondary"):
        for e in registry[tier]:
            conditions[e["id"]] = build_any(e, frames)
            entry_map[e["id"]] = {**e, "tier": tier}
    return Context(frame["close"], frame["hsi_open"], frame["high"], frame["low"],
                   long_open, long_close, conditions, entry_map, m4)


def load_flagged_picks() -> list[dict]:
    m4json = json.loads(
        (Path(__file__).resolve().parents[1] / "report" / "m4-candidates.json").read_text(
            encoding="utf-8"
        )
    )
    return m4json["selected"]["L|long_flat"]["picks"]


def shadow_one(ctx: Context, pick: dict, m4: dict, ks: dict, refresh_problems: list[str],
               lo: int, hi: int) -> dict:
    cand = _cand_from_public(pick, m4)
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
        cost_side=0.001, short_fee_annual=0.025,
        window_start=ctx.idx[lo], window_end=ctx.idx[hi - 1],
    )
    trades = r["trades"]
    losses = consecutive_losing_trades(trades)
    dd = window_maxdd(r["factors"][lo:hi])
    wf_dd = abs(float(pick["maxdd"]))
    reasons: list[str] = []
    if losses >= int(ks["consecutive_losing_trades"]):
        reasons.append(f"consecutive_losing_trades={losses}")
    if dd < -(wf_dd * 1.5):
        reasons.append(f"window_maxdd={dd:.1%} breached {wf_dd * 1.5:.1%}")
    if refresh_problems:
        reasons.append("data_gate_failures")
    return {
        "candidate": pick["id"],
        "slot_status": pick["slot"],
        "position_open": bool(r["held"][hi - 1]),
        "entry_trigger_today": bool(trig.iloc[hi - 1]),
        "exit_trigger_today": (
            bool(exit_trig.iloc[hi - 1]) if ex["exit_rule"] != "fixed" else None
        ),
        "n_trades_window": len(trades),
        "recent_trades": [
            {k: t[k] for k in ("entry_date", "exit_date", "dir", "reason", "truncated", "ret")}
            for t in trades[-5:]
        ],
        "window_maxdd": round(dd, 6),
        "kill_switch_status": {
            "active": bool(reasons),
            "reasons": reasons,
            "restart": "manual_only_qoder_review",
        },
    }


def main(refresh: bool = True, out_path: str | None = None) -> int:
    m5 = load_named("m5")
    m4 = load_named("m4")
    m3 = load_spec()
    refresh_problems: list[str] = []
    if refresh:
        refresh_problems = refresh_data()
        print(f"[refresh] problems: {refresh_problems or 'none'}")
    ctx = build_context(m4, m3)
    picks = load_flagged_picks()
    days = int(m5["daily_signal"]["replay_window_days"])
    hi = len(ctx.idx)
    lo = max(0, hi - days)
    ks = m5["daily_signal"]["kill_switch"]
    reports = [shadow_one(ctx, p, m4, ks, refresh_problems, lo, hi) for p in picks]
    out = {
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "mode": "dry_run_shadow_only",
        "as_of": str(ctx.idx[hi - 1].date()),
        "replay_window_days": days,
        "refresh_problems": refresh_problems,
        "disclaimer": (
            "No deployable strategy this round (see strategy cards executive "
            "summary). Shadow monitoring only; nothing here is a trade signal."
        ),
        "candidates": reports,
    }
    path = Path(out_path) if out_path else DEFAULT_OUT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {path}")
    for r in reports:
        ks_state = "KILL" if r["kill_switch_status"]["active"] else "ok"
        print(f"  [{ks_state}] {r['candidate']} pos_open={r['position_open']} "
              f"entry_today={r['entry_trigger_today']} n={r['n_trades_window']} "
              f"dd={r['window_maxdd']:+.2%}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-refresh", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    sys.exit(main(refresh=not args.no_refresh, out_path=args.out))
