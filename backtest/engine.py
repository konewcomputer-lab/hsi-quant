"""Baseline event engine for the m1b 3-year headline slice.

Pre-registered execution (plan-v1.1 §5 + m1b directive 2026-11-19):
- signal evaluated on the close of day t; entry at t+1 (S1 bucket at open,
  S2/S3/L at close)
- exit after `horizon` trading days in the same mode (open for S1, close else)
- triggers during an open position are ignored (no queueing, no early exit)
- cost `cost_side` per side, charged on the entry and the exit day
- long leg trades the 2800.HK adjusted close (tradable, total-return);
  short leg is the §9 mechanistic daily -1x reset on ^HSI minus daily fee
  (default 1.25%/yr; M1 empirical anchor ~-2.5%/yr, sensitivity is M4 scope)
- exit beyond the window is clamped to the last in-window day at close and
  the trade is flagged truncated
"""

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def perf_metrics(daily_ret: np.ndarray, trading_days: int = TRADING_DAYS) -> dict:
    """daily_ret: simple daily returns inside the window (1-D array)."""
    if len(daily_ret) == 0:
        return {}
    eq = np.cumprod(1.0 + daily_ret)
    days = len(daily_ret)
    total = float(eq[-1] - 1.0)
    cagr = float(eq[-1] ** (trading_days / days) - 1.0)
    mu = float(np.mean(daily_ret))
    sd = float(np.std(daily_ret, ddof=1)) if days > 1 else 0.0
    sharpe = float(mu / sd * np.sqrt(trading_days)) if sd > 0 else None
    downside = daily_ret[daily_ret < 0]
    dsd = float(np.std(downside, ddof=1)) if len(downside) > 1 else 0.0
    sortino = float(mu / dsd * np.sqrt(trading_days)) if dsd > 0 else None
    peak = np.maximum.accumulate(eq)
    maxdd = float((eq / peak - 1.0).min())
    calmar = cagr / abs(maxdd) if maxdd < 0 else None
    return {
        "total_return": round(total, 6),
        "cagr": round(cagr, 6),
        "vol_ann": round(sd * np.sqrt(trading_days), 6),
        "sharpe": None if sharpe is None else round(sharpe, 4),
        "sortino": None if sortino is None else round(sortino, 4),
        "maxdd": round(maxdd, 6),
        "calmar": None if calmar is None else round(calmar, 4),
        "window_days": int(days),
    }


def run_strategy(
    trig_long: pd.Series,
    trig_short: pd.Series,
    long_flat: bool,
    exit_rule: str,
    horizon,
    exec_open: bool,
    long_open: pd.Series,
    long_close: pd.Series,
    ref_open: pd.Series,
    ref_close: pd.Series,
    exit_trig: pd.Series | None = None,
    atr_pct: pd.Series | None = None,
    trail_k: float | None = None,
    cap_days: int | None = None,
    cost_side: float = 0.001,
    short_fee_annual: float = 0.0125,
    window_start=None,
    window_end=None,
) -> dict:
    """M4 generalized combo engine (m1b run_baseline stays untouched for reproducibility).

    exit_rule: "fixed" (hold `horizon` days) | "opposite" (exit on `exit_trig` at
    close t, executed t+1) | "atr_trail" (k*ATR% trailing, checked from the day
    after entry). opposite/atr trades hard-cap at `cap_days`. Entries restricted
    to [window_start, window_end]; every trade truncates at the window end.
    Returns daily factors, held mask and per-trade records (with exit reason).
    """
    idx = long_close.index
    n = len(idx)
    if not (
        long_open.index.equals(idx)
        and ref_open.index.equals(idx)
        and ref_close.index.equals(idx)
        and trig_long.index.equals(idx)
        and trig_short.index.equals(idx)
    ):
        raise ValueError("all series must share one aligned index")
    if exit_rule in ("opposite", "atr_trail") and window_end is None and cap_days is None:
        raise ValueError(f"{exit_rule} requires cap_days")
    tl = trig_long.to_numpy(dtype=bool)
    ts = trig_short.to_numpy(dtype=bool)
    lo = long_open.to_numpy(dtype=float)
    lc = long_close.to_numpy(dtype=float)
    ro = ref_open.to_numpy(dtype=float)
    rc = ref_close.to_numpy(dtype=float)
    et = exit_trig.to_numpy(dtype=bool) if exit_trig is not None else None
    atrp = atr_pct.to_numpy(dtype=float) if atr_pct is not None else None
    fee_d = short_fee_annual / TRADING_DAYS

    w_lo = 0 if window_start is None else int(idx.searchsorted(pd.Timestamp(window_start), "left"))
    w_hi = n if window_end is None else int(idx.searchsorted(pd.Timestamp(window_end), "right"))
    last = w_hi - 1

    factors = np.ones(n)
    held = np.zeros(n, dtype=bool)
    trades: list[dict] = []
    pos_until = -1
    for t in range(max(0, w_lo - 1), min(last, n - 1)):
        e = t + 1
        if e > last or e <= pos_until:
            continue
        d = 1 if tl[t] else (-1 if (not long_flat and ts[t]) else 0)
        if d == 0:
            continue
        po, pc = (lo, lc) if d == 1 else (ro, rc)
        reason = ""
        if exit_rule == "fixed":
            x = e + int(horizon)
            reason = "horizon" if x <= last else "window_end"
            if x > last:
                x = last
        elif exit_rule == "opposite":
            x = None
            for t2 in range(e, last):
                if et[t2]:
                    x = t2 + 1
                    reason = "opposite"
                    break
            if x is None:
                x = min(e + int(cap_days), last)
                reason = "cap" if e + int(cap_days) <= last else "window_end"
        elif exit_rule == "atr_trail":
            x = None
            ext = pc[e]
            for t2 in range(e + 1, last):
                ext = max(ext, pc[t2]) if d == 1 else min(ext, pc[t2])
                hit = (
                    pc[t2] < ext * (1.0 - float(trail_k) * atrp[t2])
                    if d == 1
                    else pc[t2] > ext * (1.0 + float(trail_k) * atrp[t2])
                )
                if hit:
                    x = t2 + 1
                    reason = "trail"
                    break
            if x is None:
                x = min(e + int(cap_days), last)
                reason = "cap" if e + int(cap_days) <= last else "window_end"
        else:
            raise ValueError(f"unknown exit_rule: {exit_rule}")
        if x <= e:
            continue

        price_days: list[tuple[int, float]] = []
        if exec_open and reason != "window_end":
            ent_ok = bool(np.isfinite(po[e]) and po[e] > 0)
            xit_ok = bool(np.isfinite(po[x]) and po[x] > 0)
            price_days.append((e, pc[e] / po[e] if ent_ok else 1.0))
            for t2 in range(e + 1, x):
                price_days.append((t2, pc[t2] / pc[t2 - 1]))
            price_days.append((x, po[x] / pc[x - 1] if xit_ok else pc[x] / pc[x - 1]))
            fee_days = set(range(e, x + 1))
        else:
            price_days.append((e, 1.0))  # entry at close_e: cost only, no price move
            for t2 in range(e + 1, x + 1):
                price_days.append((t2, pc[t2] / pc[t2 - 1]))
            fee_days = set(range(e + 1, x + 1))
        cost_days = {e, x}
        tf = 1.0
        for t2, ratio in price_days:
            f = ratio if d == 1 else 1.0 - (ratio - 1.0)
            if d == -1 and t2 in fee_days:
                f -= fee_d
            if t2 in cost_days:
                f *= 1.0 - cost_side
            factors[t2] *= f
            held[t2] = True
            tf *= f
        trades.append(
            {
                "dir": int(d),
                "entry_pos": int(e),
                "exit_pos": int(x),
                "entry_date": str(idx[e].date()),
                "exit_date": str(idx[x].date()),
                "reason": reason,
                "truncated": reason == "window_end",
                "ret": float(tf - 1.0),
            }
        )
        pos_until = x
    return {
        "factors": factors,
        "held": held,
        "trades": trades,
        "w_lo": w_lo,
        "w_hi": w_hi,
        "n_trades": len(trades),
    }


def run_baseline(
    trig_long: pd.Series,
    trig_short: pd.Series,
    long_flat: bool,
    horizon: int,
    exec_open: bool,
    long_open: pd.Series,
    long_close: pd.Series,
    ref_open: pd.Series,
    ref_close: pd.Series,
    cost_side: float = 0.001,
    short_fee_annual: float = 0.0125,
    window_start=None,
    window_end=None,
) -> dict:
    """One strategy x mode x bucket run. All series must share one aligned index."""
    idx = long_close.index
    if not (
        long_open.index.equals(idx)
        and ref_open.index.equals(idx)
        and ref_close.index.equals(idx)
        and trig_long.index.equals(idx)
        and trig_short.index.equals(idx)
    ):
        raise ValueError("all series must share one aligned index")
    n = len(idx)
    tl = trig_long.to_numpy(dtype=bool)
    ts = trig_short.to_numpy(dtype=bool)
    lo = long_open.to_numpy(dtype=float)
    lc = long_close.to_numpy(dtype=float)
    ro = ref_open.to_numpy(dtype=float)
    rc = ref_close.to_numpy(dtype=float)
    fee_d = short_fee_annual / TRADING_DAYS

    w_lo = 0 if window_start is None else int(idx.searchsorted(pd.Timestamp(window_start), "left"))
    w_hi = n if window_end is None else int(idx.searchsorted(pd.Timestamp(window_end), "right"))
    last = w_hi - 1

    trades: list[tuple[int, int, int, bool]] = []
    pos_until = -1
    for t in range(n - 1):
        e = t + 1
        if e < w_lo or e > last or e <= pos_until:
            continue
        d = 1 if tl[t] else (-1 if (not long_flat and ts[t]) else 0)
        if d == 0:
            continue
        x = e + horizon
        truncated = x > last
        if truncated:
            x = last
        if x <= e:
            continue
        trades.append((d, e, x, truncated))
        pos_until = x

    factors = np.ones(n)
    held = np.zeros(n, dtype=bool)
    trade_factors: list[float] = []
    for d, e, x, truncated in trades:
        po, pc = (lo, lc) if d == 1 else (ro, rc)
        price_days: list[tuple[int, float]] = []
        if exec_open and not truncated:
            ent_ok = bool(np.isfinite(po[e]) and po[e] > 0)
            xit_ok = bool(np.isfinite(po[x]) and po[x] > 0)
            price_days.append((e, pc[e] / po[e] if ent_ok else 1.0))
            for t2 in range(e + 1, x):
                price_days.append((t2, pc[t2] / pc[t2 - 1]))
            price_days.append((x, po[x] / pc[x - 1] if xit_ok else pc[x] / pc[x - 1]))
            fee_days = set(range(e, x + 1))
        else:
            price_days.append((e, 1.0))  # entry at close_e: cost only, no price move
            for t2 in range(e + 1, x + 1):
                price_days.append((t2, pc[t2] / pc[t2 - 1]))
            fee_days = set(range(e + 1, x + 1))
        cost_days = {e, x}
        tf = 1.0
        for t2, ratio in price_days:
            f = ratio if d == 1 else 1.0 - (ratio - 1.0)
            if d == -1 and t2 in fee_days:
                f -= fee_d
            if t2 in cost_days:
                f *= 1.0 - cost_side
            factors[t2] *= f
            held[t2] = True
            tf *= f
        trade_factors.append(tf)

    rets = np.array(trade_factors) - 1.0 if trade_factors else np.array([])
    n_tr = int(len(trade_factors))
    n_long = int(sum(1 for d, *_ in trades if d == 1))
    n_trunc = int(sum(1 for *_, tr in trades if tr))
    wins = rets[rets > 0]
    losses = rets[rets <= 0]
    gross_win = float(wins.sum())
    gross_loss = float(losses.sum())
    avg = float(rets.mean()) if n_tr else None
    std = float(rets.std(ddof=1)) if n_tr > 1 else None
    ci95 = None
    if n_tr >= 2 and std is not None:
        half = 1.96 * std / np.sqrt(n_tr)
        ci95 = [round(avg - half, 6), round(avg + half, 6)]

    win_ret = factors[w_lo:w_hi] - 1.0
    metrics = perf_metrics(win_ret)
    return {
        **metrics,
        "horizon": int(horizon),
        "exec_mode": "t+1_open" if exec_open else "t+1_close",
        "n_trades": n_tr,
        "n_long": n_long,
        "n_short": n_tr - n_long,
        "n_truncated": n_trunc,
        "exposure": round(float(held[w_lo:w_hi].mean()) if w_hi > w_lo else 0.0, 4),
        "win_rate": round(float(len(wins) / n_tr), 4) if n_tr else None,
        "profit_factor": round(gross_win / abs(gross_loss), 4) if gross_loss < 0 else None,
        "avg_trade_ret": round(avg, 6) if avg is not None else None,
        "avg_hold_days": (
            round(float(np.mean([x - e + 1 for _, e, x, _ in trades])), 2) if trades else None
        ),
        "trade_ci95": ci95,
        "low_confidence": bool(n_tr < 30),
    }
