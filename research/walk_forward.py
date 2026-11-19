"""M4 walk-forward orchestration: folds, candidate evaluation, beam search, batteries.

HARD PROTECTION (m4_spec.yaml): fold val years stop at 2019; the test window
(2020+) and the 3y headline slice are never read here. No parameter fitting
occurs - candidates are fully pre-registered, folds are out-of-sample by
construction, and the purge is kept for protocol compliance.
"""

import copy

import numpy as np
import pandas as pd
from scipy import stats as sps

from backtest.engine import TRADING_DAYS, run_strategy
from features.indicators import atr_wilder

FOLD_YEARS = list(range(1995, 2020))  # pre-registered: all strictly before the test window
FIXED_VAL_YEARS = set(range(2015, 2020))
GAMMA = 0.5772156649015329
BUCKETS = ("S1", "S2", "S3", "L")
MODES = ("long_flat", "long_short")


def build_blended_long_leg(close: pd.Series, hsi_open: pd.Series,
                           tr: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Blended long leg per m4_spec: 2800.HK where available (2008+), index proxy before.

    Scale rules (locked by tests):
    1. Yahoo raw opens rescaled onto the adjusted-close scale
       (open_adj = raw_open * adj_close/raw_close); the M4 first run mixed raw
       opens with adjusted closes (phantom -37%/+57% days) - fixed, tested.
    2. ETF-missing days on the ^HSI calendar (typhoon/half sessions, e.g.
       2025-10-24, 2026-11-18) are carried FLAT (ffill last ETF value); the ETF
       did not trade. NEVER fall back to index scale - a fallback injects
       x1000/x0.001 whipsaws (voided final-eval run #1).
    3. Pre-ETF era (before 2008-01): ^HSI research proxy, disclosed.
    """
    adj_close = tr["adj_close"].reindex(close.index)
    raw_close = tr["close"].reindex(close.index)
    factor = adj_close / raw_close
    open_adj = tr["open"].reindex(close.index) * factor
    bad = ~(open_adj > 0)  # M1 finding: dirty zero-open rows in 2800.HK
    open_adj[bad] = adj_close[bad]
    open_adj = open_adj.ffill()
    adj_close = adj_close.ffill()
    long_close = close.where(adj_close.isna(), adj_close)
    long_open = hsi_open.where(open_adj.isna(), open_adj)
    return long_close, long_open


def fold_windows(idx: pd.DatetimeIndex) -> list[tuple[int, int, int]]:
    out = []
    for y in FOLD_YEARS:
        lo = int(idx.searchsorted(pd.Timestamp(f"{y}-01-01"), "left"))
        hi = int(idx.searchsorted(pd.Timestamp(f"{y}-12-31"), "right"))
        if hi - lo > 30:
            out.append((y, lo, hi))
    return out


class Context:
    """Precomputed arrays shared by every candidate evaluation."""

    def __init__(self, close, hsi_open, high, low, long_open, long_close,
                 conditions, entry_map, spec):
        self.idx = close.index
        self.close = close
        self.hsi_open = hsi_open
        self.high = high
        self.low = low
        self.long_open = long_open
        self.long_close = long_close
        self.conditions = conditions
        self.entry_map = entry_map  # id -> registry entry dict (kind, params, family)
        self.spec = spec
        self.atr_pct = atr_wilder(close, high, low, 14) / close
        self.folds = fold_windows(self.idx)
        self.entry_ids = [e for e in conditions if entry_map.get(e, {}).get("tier") == "primary"]
        self.filter_ids = [e for e in conditions if entry_map.get(e, {}).get("tier") == "secondary"]


def exit_specs(spec: dict, bucket: str, entry: str | None = None) -> list[tuple[str, dict]]:
    rules = spec["search_space"]["exit_rules"]
    horizons = rules["fixed_horizons"][bucket]
    cap = int(rules["caps"][bucket])
    out = [(f"fixed{h}", {"exit_rule": "fixed", "horizon": int(h)}) for h in horizons]
    no_opposite = spec["search_space"].get("entries_without_opposite_exit", [])
    if entry is None or entry not in no_opposite:
        out.append(("opposite", {"exit_rule": "opposite", "cap_days": cap}))
    for k in rules["atr_trail"]["k_grid"]:
        out.append((f"atr{k}", {"exit_rule": "atr_trail", "trail_k": float(k), "cap_days": cap}))
    return out


def candidate_id(cand: dict) -> str:
    return "|".join([cand["entry"], cand["bucket"], cand["exit_label"],
                     ",".join(cand["filters"]) or "-"])


def _aggregate(rets: list, helds: list, trades: list) -> dict:
    r = np.concatenate(rets) if rets else np.array([])
    base: dict = {"n_days": int(len(r))}
    if len(r) > 1 and float(np.std(r, ddof=1)) > 0.0:
        eq = np.cumprod(1.0 + r)
        mu, sd = float(np.mean(r)), float(np.std(r, ddof=1))
        peak = np.maximum.accumulate(eq)
        base.update(
            sharpe=mu / sd * np.sqrt(TRADING_DAYS),
            total_return=float(eq[-1] - 1.0),
            maxdd=float((eq / peak - 1.0).min()),
            vol=sd * np.sqrt(TRADING_DAYS),
        )
    else:
        base.update(sharpe=None, total_return=None, maxdd=None, vol=None)
    tr = np.array([t["ret"] for t in trades]) if trades else np.array([])
    n_tr = int(len(trades))
    n_long = int(sum(1 for t in trades if t["dir"] == 1))
    wins = tr[tr > 0] if n_tr else tr
    losses = tr[tr <= 0] if n_tr else tr
    gross_loss = float(losses.sum())
    return {
        **base,
        "n_trades": n_tr,
        "n_long": n_long,
        "n_short": n_tr - n_long,
        "n_truncated": int(sum(1 for t in trades if t["truncated"])),
        "win_rate": float(len(wins) / n_tr) if n_tr else None,
        "profit_factor": float(wins.sum() / abs(gross_loss)) if gross_loss < 0 else None,
        "avg_trade_ret": float(tr.mean()) if n_tr else None,
        "exposure": float(np.concatenate(helds).mean()) if helds else 0.0,
    }


def build_analysis_frame(m3_spec: dict) -> dict:
    """Canonical analysis frame (identical construction to the M4 run):
    gated close (>50bp rule), partial-bar cutoff, aligned high/low/open."""
    from data import cache as data_cache
    from research import event_study

    hsi = data_cache.load_cache("hsi_yf")
    ak = data_cache.load_cache("hsi_ak")
    tr = data_cache.load_cache("tr2800_yf")
    close, gate_rows = event_study.gated_close(
        hsi["close"], ak["close"], gate_bp=50.0, log_path=None
    )
    cutoff = pd.Timestamp(m3_spec["sample"]["partial_bar_cutoff"])
    close = close[close.index < cutoff]
    return {
        "close": close,
        "high": hsi["high"][hsi.index < cutoff],
        "low": hsi["low"][hsi.index < cutoff],
        "hsi_open": hsi["open"][hsi.index < cutoff],
        "tr": tr,
        "gate_rows": gate_rows,
    }


def evaluate_candidate(ctx: Context, cand: dict, cost_side: float = 0.001,
                       short_fee: float = 0.025, exec_override: bool | None = None,
                       conditions_override: dict | None = None,
                       folds: list | None = None):
    """Run one candidate over WF folds (or custom folds); metrics never read a
    day beyond the fold window (trades truncate at each fold end)."""
    """Run one candidate over all 25 WF folds; metrics never read past 2019-12-31."""
    spec = ctx.spec
    direction = spec["search_space"]["entry_direction"][cand["entry"]]
    conds = conditions_override if conditions_override is not None else ctx.conditions
    trig = conds[cand["entry"]]
    for f in cand["filters"]:
        trig = trig & conds[f]
    false = pd.Series(False, index=ctx.idx)
    if direction == "long":
        trig_l, trig_s, long_flat = trig, false, True
    else:
        trig_l, trig_s, long_flat = false, trig, False
    pair = spec["search_space"]["opposite_exit_pair"].get(cand["entry"])
    exit_trig = (
        conds[pair]
        if pair is not None
        else pd.Series(False, index=ctx.idx)  # no-opposite entries never use it
    )
    ex = cand["exit"]
    exec_open = (cand["bucket"] == "S1") if exec_override is None else exec_override

    rets, helds, trade_recs = [], [], []
    sub_rets, sub_trades = [], []
    for y, lo, hi in (folds if folds is not None else ctx.folds):
        r = run_strategy(
            trig_l, trig_s, long_flat,
            exit_rule=ex["exit_rule"], horizon=ex.get("horizon"), exec_open=exec_open,
            long_open=ctx.long_open, long_close=ctx.long_close,
            ref_open=ctx.hsi_open, ref_close=ctx.close,
            exit_trig=exit_trig, atr_pct=ctx.atr_pct,
            trail_k=ex.get("trail_k"), cap_days=ex.get("cap_days"),
            cost_side=cost_side, short_fee_annual=short_fee,
            window_start=ctx.idx[lo], window_end=ctx.idx[hi - 1],
        )
        rets.append(r["factors"][lo:hi] - 1.0)
        helds.append(r["held"][lo:hi])
        trade_recs.extend(r["trades"])
        if y in FIXED_VAL_YEARS:
            sub_rets.append(r["factors"][lo:hi] - 1.0)
            sub_trades.extend(r["trades"])
    metrics = _aggregate(rets, helds, trade_recs)
    sub = _aggregate(sub_rets, [], sub_trades)
    metrics["fixed_val"] = {
        k: sub[k] for k in ("sharpe", "total_return", "maxdd", "n_trades")
    }
    return metrics


def constraint_check(bucket: str, m: dict, spec: dict) -> tuple[bool, list[str]]:
    cons = spec["selection"]["constraints"]
    fails: list[str] = []
    if m["maxdd"] is None or m["maxdd"] < -float(cons["maxdd"][bucket]):
        fails.append(f"maxdd>={cons['maxdd'][bucket]:.0%}")
    if m["n_trades"] < int(cons["min_trades"][bucket]):
        fails.append(f"trades<{cons['min_trades'][bucket]}")
    return (not fails), fails


def _rank_key(rec):
    sh = rec["sharpe"]
    return (sh is not None, sh if sh is not None else -1e9)


def _record(ctx: Context, cand: dict, metrics: dict) -> dict:
    ok, fails = constraint_check(cand["bucket"], metrics, ctx.spec)
    return {
        "id": candidate_id(cand),
        "entry": cand["entry"],
        "direction": ctx.spec["search_space"]["entry_direction"][cand["entry"]],
        "bucket": cand["bucket"],
        "exit": cand["exit_label"],
        "filters": cand["filters"],
        "sharpe": metrics["sharpe"],
        "total_return": metrics["total_return"],
        "maxdd": metrics["maxdd"],
        "vol": metrics["vol"],
        "n_trades": metrics["n_trades"],
        "n_long": metrics["n_long"],
        "n_short": metrics["n_short"],
        "n_truncated": metrics["n_truncated"],
        "win_rate": metrics["win_rate"],
        "profit_factor": metrics["profit_factor"],
        "avg_trade_ret": metrics["avg_trade_ret"],
        "exposure": metrics["exposure"],
        "fixed_val": metrics["fixed_val"],
        "constraints_ok": ok,
        "constraint_fails": fails,
        "_cand": cand,
    }


def _public(rec: dict) -> dict:
    return {k: v for k, v in rec.items() if not k.startswith("_")}


def beam_search(ctx: Context, spec: dict) -> list[dict]:
    """Pre-registered beam: base (entry x bucket x exit), then +1/+2/+3 filters."""
    width = int(spec["search_space"]["beam_width"])
    attempts: list[dict] = []
    base_by_bucket: dict = {b: [] for b in BUCKETS}
    for bucket in BUCKETS:
        for entry in ctx.entry_ids:
            for label, ex in exit_specs(spec, bucket, entry=entry):
                cand = {"entry": entry, "bucket": bucket, "exit_label": label,
                        "exit": ex, "filters": []}
                rec = _record(ctx, cand, evaluate_candidate(ctx, cand))
                attempts.append(rec)
                base_by_bucket[bucket].append((cand, rec))
    beam = {}
    for b in BUCKETS:
        ranked = sorted(base_by_bucket[b], key=lambda cr: _rank_key(cr[1]), reverse=True)
        beam[b] = ranked[:width]
    max_conditions = int(spec["search_space"]["max_conditions"])
    for _level in range(2, max_conditions + 1):
        for b in BUCKETS:
            frontier = []
            for cand, _rec in beam[b]:
                for f in ctx.filter_ids:
                    if f in cand["filters"]:
                        continue
                    nc = {**cand, "filters": [*cand["filters"], f]}
                    rec = _record(ctx, nc, evaluate_candidate(ctx, nc))
                    attempts.append(rec)
                    frontier.append((nc, rec))
            beam[b] = sorted(frontier, key=lambda cr: _rank_key(cr[1]), reverse=True)[:width]
    return attempts


def select_top(ctx: Context, spec: dict, attempts: list[dict]) -> dict:
    """Top-k per bucket x mode; passing candidates first, then labelled descriptive."""
    top_k = int(spec["selection"]["top_k"])
    selected: dict = {}
    for bucket in BUCKETS:
        for mode in MODES:
            pool = [a for a in attempts if a["bucket"] == bucket]
            if mode == "long_flat":
                pool = [a for a in pool if a["direction"] == "long"]
            ranked = sorted(pool, key=_rank_key, reverse=True)
            passing = [a for a in ranked if a["constraints_ok"]]
            picks: list[dict] = []
            for a in passing[:top_k]:
                picks.append({**_public(a), "slot": "passing"})
            for a in [x for x in ranked if not x["constraints_ok"]][: top_k - len(picks)]:
                picks.append({**_public(a), "slot": "descriptive",
                             "constraint_fails": a["constraint_fails"]})
            selected[f"{bucket}|{mode}"] = {
                "passing_count": len(passing),
                "picks": picks,
            }
    return selected


def dsr_inputs(attempts: list[dict]) -> dict:
    shs = [a["sharpe"] for a in attempts if a["sharpe"] is not None]
    sr_daily = [s / np.sqrt(TRADING_DAYS) for s in shs]
    return {
        "n_trials": int(len(attempts)),
        "n_with_sharpe": int(len(shs)),
        "sigma_daily": float(np.std(sr_daily, ddof=1)) if len(sr_daily) > 1 else None,
    }


def dsr_probability(sharpe_ann: float | None, n_days: int, sigma_d: float | None,
                    n_trials: int) -> float | None:
    """Bailey/Lopez de Prado deflated Sharpe probability (compact, pre-registered)."""
    if sharpe_ann is None or sigma_d is None or n_trials < 2 or sigma_d <= 0:
        return None
    sr_d = sharpe_ann / np.sqrt(TRADING_DAYS)
    e_max = sigma_d * (
        (1 - GAMMA) * sps.norm.ppf(1 - 1 / n_trials)
        + GAMMA * sps.norm.ppf(1 - 1 / (n_trials * np.e))
    )
    se = np.sqrt((1 + 0.5 * sr_d**2) / max(n_days, 1))
    return float(sps.norm.cdf((sr_d - e_max) / se))


def run_batteries(ctx: Context, rec: dict, registry: dict, spec: dict) -> dict:
    """Cost / fee / execution / plateau batteries for a selected candidate (val only)."""
    cand = rec["_cand"] if "_cand" in rec else _cand_from_public(rec, spec)
    out: dict = {}
    cost_rows = []
    for c in (0.0005, 0.0015, 0.002, 0.003):
        m = evaluate_candidate(ctx, cand, cost_side=c)
        cost_rows.append({
            "cost_side_pct": round(c * 100, 2),
            "sharpe": _round(m["sharpe"]), "total_return": _round(m["total_return"]),
        })
    out["cost_side"] = cost_rows  # baseline 0.1% is the main-run record itself
    if rec["direction"] == "short":
        fee_rows = []
        for f in (0.010, 0.025, 0.030):
            m = evaluate_candidate(ctx, cand, short_fee=f)
            fee_rows.append({
                "fee_annual_pct": round(f * 100, 2),
                "sharpe": _round(m["sharpe"]), "total_return": _round(m["total_return"]),
            })
        out["short_fee"] = fee_rows
    if cand["bucket"] == "S1":
        m = evaluate_candidate(ctx, cand, exec_override=False)
        out["exec_close_sens"] = {"sharpe": _round(m["sharpe"]),
                                  "total_return": _round(m["total_return"])}
    fam = ctx.entry_map[cand["entry"]]["family"]
    grid_spec = None
    if fam == "macd":
        grid_spec = registry["plateau_checks"]["macd_state_up"]
    elif fam == "bb":
        grid_spec = registry["plateau_checks"]["bb_meanrev_long"]
    if grid_spec is not None:
        entry_def = ctx.entry_map[cand["entry"]]
        variants = []
        for params in grid_spec["grid"]:
            kind = entry_def["kind"]
            if set(params) != set(entry_def["params"]):
                continue  # e.g. bb_squeeze has extra sq_* keys -> grid not applicable
            cond = _build_raw(ctx, kind, params, entry_def["warmup_days"])
            ctx2 = copy.copy(ctx)
            ctx2.conditions = {**ctx.conditions, cand["entry"]: cond}
            m = evaluate_candidate(ctx2, cand, conditions_override=ctx2.conditions)
            variants.append({"params": params, "sharpe": _round(m["sharpe"]),
                             "total_return": _round(m["total_return"])})
        shs = [v["sharpe"] for v in variants if v["sharpe"] is not None]
        default_sh = rec["sharpe"]
        ok = bool(
            shs and all(s > 0 for s in shs)
            and default_sh is not None and default_sh > 0
            and float(np.median(shs)) >= 0.5 * default_sh
        )
        out["plateau"] = {"variants": variants, "plateau_ok": ok}
    return out


def _cand_from_public(rec: dict, spec: dict) -> dict:
    ex = exit_from_label(rec["exit"], rec["bucket"], spec)
    return {"entry": rec["entry"], "bucket": rec["bucket"],
            "exit_label": rec["exit"], "exit": ex, "filters": rec["filters"]}


def exit_from_label(label: str, bucket: str, spec: dict) -> dict:
    for lab, ex in exit_specs(spec, bucket):
        if lab == label:
            return ex
    raise KeyError(label)


def _build_raw(ctx: Context, kind: str, params: dict, warmup: int) -> pd.Series:
    from features.conditions import KINDS

    out = KINDS[kind](params, ctx.close, ctx.high, ctx.low)
    out = out.fillna(False).astype(bool)
    if warmup > 0:
        out.iloc[:warmup] = False
    return out


def _round(v):
    return None if v is None else round(float(v), 4)
