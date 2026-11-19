"""Daily shadow signal (DRY-RUN ONLY) for the R3 SHADOW-PENDING universe.

Universe: report/shadow-config.json (frozen R3 L top-3 ids; Qoder shadow start
order 2026-11-19). R1 L-3 has retired from active shadow (history preserved in
report/signal-dryrun-r1-era.json + git history); R2 is in no shadow universe by
design. The locked r3_spec is untouched.

Discipline:
- append-only log at report/shadow-log.jsonl: one record per trading day,
  same-date reruns are skipped, nothing is ever rewritten
- ruling guard: status is SHADOW-PENDING until start + 12 months AND >=10
  completed trades; a promotion attempt before eligibility raises; even after
  eligibility this script only flags ELIGIBLE-FOR-RULING - the ruling itself
  is a Qoder order, never an automatic output
- before the start date the script reports PRE-SHADOW and does not touch the log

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

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "report" / "signal-dryrun.json"
SHADOW_CONFIG = ROOT / "report" / "shadow-config.json"
SHADOW_LOG = ROOT / "report" / "shadow-log.jsonl"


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
    return list(data_cache.verify_cache())


def build_context(spec: dict, m3: dict) -> Context:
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
                   long_open, long_close, conditions, entry_map, spec)


def load_shadow_config() -> dict:
    if not SHADOW_CONFIG.exists():
        raise FileNotFoundError(
            "report/shadow-config.json missing - run: uv run python -m ops.init_shadow"
        )
    config = json.loads(SHADOW_CONFIG.read_text(encoding="utf-8"))
    # canonicalization guard (Qoder shadow revision order): the universe must
    # be 3 INDEPENDENT strategies - no AND-permutation duplicates allowed
    keys = [(c["entry"], frozenset(c["filters"])) for c in config["candidates"]]
    if len(keys) != len(set(keys)):
        raise ValueError("shadow universe contains duplicate (entry, filter-set) entries")
    return config


def months_elapsed(start: pd.Timestamp, as_of: pd.Timestamp) -> int:
    return (as_of.year - start.year) * 12 + (as_of.month - start.month)


def ruling_eligibility(config: dict, as_of: pd.Timestamp, trades_to_date: int) -> dict:
    """Ruling guard: eligibility = start + 12 months AND >= min trades."""
    el = config["ruling_eligibility"]
    start = pd.Timestamp(config["start_date"])
    months = months_elapsed(start, pd.Timestamp(as_of))
    reasons = []
    if months < int(el["min_months"]):
        reasons.append(f"months={months}<{el['min_months']}")
    if trades_to_date < int(el["min_trades_L"]):
        reasons.append(f"trades={trades_to_date}<{el['min_trades_L']}")
    return {"eligible": not reasons, "months_elapsed": months,
            "trades_to_date": trades_to_date, "reasons": reasons}


def demand_promotion(config: dict, as_of: pd.Timestamp, trades_to_date: int) -> str:
    """HARD GUARD: promotion output before eligibility is refused, always."""
    el = ruling_eligibility(config, as_of, trades_to_date)
    if not el["eligible"]:
        raise RuntimeError(
            f"promotion refused before eligibility: {el['reasons']} "
            "(status stays SHADOW-PENDING; ruling is a Qoder order)"
        )
    return "ELIGIBLE-FOR-RULING - awaiting Qoder ruling order"


def append_shadow_log(path: Path, as_of: pd.Timestamp, reports: list[dict]) -> bool:
    """Append-only: one line per trading day; same-date reruns are skipped."""
    date_str = str(pd.Timestamp(as_of).date())
    if path.exists():
        lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if lines:
            last = json.loads(lines[-1])
            if str(last.get("date")) == date_str:
                return False  # idempotent per day; never rewrite
    rec = {
        "date": date_str,
        "written_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "candidates": reports,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return True


def shadow_candidate(ctx: Context, cand: dict, pick: dict, spec: dict, ks: dict,
                     lo: int, hi: int) -> dict:
    direction = spec["search_space"]["entry_direction"][cand["entry"]]
    trig = ctx.conditions[cand["entry"]]
    for f in cand["filters"]:
        trig = trig & ctx.conditions[f]
    false = pd.Series(False, index=ctx.idx)
    if direction == "long":
        trig_l, trig_s, long_flat = trig, false, True
    else:
        trig_l, trig_s, long_flat = false, trig, False
    pair = spec["search_space"]["opposite_exit_pair"].get(cand["entry"])
    exit_trig = ctx.conditions[pair] if pair is not None else false
    ex = cand["exit"]
    if lo >= hi:
        return {
            "candidate": pick["id"], "status": "PRE-SHADOW",
            "position_open": False, "entry_trigger_today": bool(trig.iloc[-1]),
            "exit_trigger_today": None, "trades_to_date": 0,
            "consecutive_losses": 0, "window_maxdd": 0.0,
            "kill_switch_status": {"active": False, "reasons": [],
                                   "restart": "manual_only_qoder_review"},
            "ruling": {"eligible": False, "months_elapsed": 0, "trades_to_date": 0,
                        "reasons": ["shadow not started"]},
        }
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
    return {
        "candidate": pick["id"],
        "position_open": bool(r["held"][hi - 1]),
        "entry_trigger_today": bool(trig.iloc[hi - 1]),
        "exit_trigger_today": (
            bool(exit_trig.iloc[hi - 1]) if ex["exit_rule"] != "fixed" else None
        ),
        "trades_to_date": len(trades),
        "consecutive_losses": losses,
        "window_maxdd": round(dd, 6),
        "recent_trades": [
            {k: t[k] for k in ("entry_date", "exit_date", "dir", "reason", "truncated", "ret")}
            for t in trades[-5:]
        ],
        "kill_switch_status": {"active": bool(reasons), "reasons": reasons,
                               "restart": "manual_only_qoder_review"},
    }


def main(refresh: bool = True, out_path: str | None = None) -> int:
    m5 = load_named("m5")
    m3 = load_spec()
    r3 = load_named("r3")
    refresh_problems: list[str] = []
    if refresh:
        refresh_problems = refresh_data()
        print(f"[refresh] problems: {refresh_problems or 'none'}")
    config = load_shadow_config()
    ctx = build_context(r3, m3)
    idx = ctx.idx
    as_of = idx[-1]
    start = pd.Timestamp(config["start_date"])
    pre_shadow = as_of < start
    lo = int(idx.searchsorted(start, "left"))
    hi = len(idx)
    ks = m5["daily_signal"]["kill_switch"]

    reports = []
    for pick in config["candidates"]:
        cand = _cand_from_public(pick, r3)
        rep = shadow_candidate(ctx, cand, pick, r3, ks, lo, hi)
        if refresh_problems:
            rep["kill_switch_status"]["active"] = True
            rep["kill_switch_status"]["reasons"].append("data_gate_failures")
        el = ruling_eligibility(config, as_of, rep["trades_to_date"])
        if pre_shadow:
            rep["status"] = "PRE-SHADOW"
        elif not el["eligible"]:
            rep["status"] = "SHADOW-PENDING"
        else:
            rep["status"] = "ELIGIBLE-FOR-RULING - awaiting Qoder ruling order"
        rep["ruling"] = el
        reports.append(rep)

    appended = False
    if not pre_shadow:
        appended = append_shadow_log(SHADOW_LOG, as_of, [
            {k: r[k] for k in ("candidate", "position_open", "entry_trigger_today",
                               "exit_trigger_today", "trades_to_date",
                               "kill_switch_status", "status")}
            for r in reports
        ])
        print(f"[shadow-log] appended={appended} as_of={as_of.date()}")

    # ---- track 2: R2c user-directed (IN-SAMPLE; separate config + log, never merged) ----
    r2c_track: dict | None = None
    r2c_path = ROOT / "report" / "r2c-shadow-config.json"
    if r2c_path.exists():
        m4 = load_named("m4")  # R2c candidates are registry-v2 entries
        r2c_config = json.loads(r2c_path.read_text(encoding="utf-8"))
        r2c_start = pd.Timestamp(r2c_config.get("shadow_start", "2026-11-20"))
        r2c_pre = as_of < r2c_start
        lo2 = int(idx.searchsorted(r2c_start, "left"))
        r2c_reports = []
        for pick in r2c_config["candidates"]:
            cand = _cand_from_public(pick, m4)
            rep = shadow_candidate(ctx, cand, pick, m4, ks, lo2, hi)
            if refresh_problems:
                rep["kill_switch_status"]["active"] = True
                rep["kill_switch_status"]["reasons"].append("data_gate_failures")
            rep["status"] = "PRE-SHADOW" if r2c_pre else "IN-SAMPLE-SHADOW-PENDING"
            rep["ruling"] = {
                "eligible": False, "trades_to_date": rep["trades_to_date"],
                "reasons": ["no promotion path defined for this track; "
                            "any ruling is a Qoder order"],
            }
            r2c_reports.append(rep)
        if not r2c_pre:
            appended2 = append_shadow_log(
                ROOT / "report" / "r2c-shadow-log.jsonl", as_of, [
                    {k: r[k] for k in ("candidate", "position_open",
                                       "entry_trigger_today", "exit_trigger_today",
                                       "trades_to_date", "kill_switch_status", "status")}
                    for r in r2c_reports
                ]
            )
            print(f"[r2c-shadow-log] appended={appended2} as_of={as_of.date()}")
        r2c_track = {
            "track": r2c_config["track"],
            "label": r2c_config["label"],
            "shadow_start": str(r2c_start.date()),
            "candidates": r2c_reports,
        }

    out = {
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "mode": "dry_run_shadow_only",
        "universe": config["candidate_ids"],
        "shadow_start": config["start_date"],
        "as_of": str(as_of.date()),
        "refresh_problems": refresh_problems,
        "disclaimer": (
            "No deployable strategy this round. Shadow monitoring only; "
            "status is SHADOW-PENDING until the ruling eligibility is met, and "
            "the ruling itself is a Qoder order - never an automatic output."
        ),
        "candidates": reports,
    }
    if r2c_track is not None:
        out["r2c_track"] = r2c_track
    path = Path(out_path) if out_path else DEFAULT_OUT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {path}")
    for r in reports:
        ks_state = "KILL" if r["kill_switch_status"]["active"] else "ok"
        print(f"  [{r['status'][:22]:22s}|{ks_state:4s}] {r['candidate']} "
              f"pos={r['position_open']} n={r['trades_to_date']} "
              f"losses={r['consecutive_losses']} dd={r['window_maxdd']:+.2%}")
    if r2c_track is not None:
        print(f"[R2c track] {r2c_track['track']} (start {r2c_track['shadow_start']})")
        for r in r2c_track["candidates"]:
            ks_state = "KILL" if r["kill_switch_status"]["active"] else "ok"
            print(f"  [{r['status'][:22]:22s}|{ks_state:4s}] {r['candidate']} "
                  f"pos={r['position_open']} n={r['trades_to_date']} "
                  f"losses={r['consecutive_losses']} dd={r['window_maxdd']:+.2%}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-refresh", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    sys.exit(main(refresh=not args.no_refresh, out_path=args.out))
