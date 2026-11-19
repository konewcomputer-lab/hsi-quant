"""M3 event-study engine: descriptive edge statistics only.

Pre-registered in research/m3_spec.yaml (sha256-locked):
- horizons [3,5,10,20,60,120,250]
- h < 60: overlapping windows, OLS + Newey-West HAC (maxlags = h)
- h >= 60: non-overlapping greedy events vs fixed-stride grid baseline, Welch t
- Benjamini-Hochberg FDR across the full condition x horizon family
- four decade sub-periods; stability = same sign (n>=5 per era) + >=2 significant
- windows containing 1989-06-05 are excluded (with/without sensitivity)
NO model selection happens here. This module describes edges, nothing more.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats as sps

GATE_LOG_PATH = Path(__file__).resolve().parents[1] / "report" / "gate-log.jsonl"


def benjamini_hochberg(pvals: np.ndarray) -> np.ndarray:
    """Vectorized BH q-values; NaN p-values pass through as NaN."""
    p = np.asarray(pvals, dtype=float)
    out = np.full_like(p, np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp)
    ranked = pp[order]
    q = ranked * m / (np.arange(m) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    qq = np.empty(m)
    qq[order] = np.clip(q, 0.0, 1.0)
    out[ok] = qq
    return out


def gated_close(
    hsi_close: pd.Series, ak_close: pd.Series, gate_bp: float = 50.0, log_path=None
) -> tuple[pd.Series, list[dict]]:
    """Apply the locked >50bp reconciliation gate (registry data_gates.close_gate)."""
    close = hsi_close.copy()
    rows: list[dict] = []
    common = hsi_close.index.intersection(ak_close.index)
    for d in common:
        a, b = float(hsi_close.loc[d]), float(ak_close.loc[d])
        rel = abs(a - b) / b
        if rel > gate_bp / 1e4:
            close.loc[d] = b
            rows.append(
                {
                    "date": str(d.date()),
                    "primary_close": a,
                    "secondary_close": b,
                    "diff_bp": round(rel * 1e4, 2),
                    "action": "use_secondary_close",
                    "source_pair": "hsi_yf/hsi_ak",
                }
            )
    if log_path is not None and rows:
        Path(log_path).parent.mkdir(parents=True, exist_ok=True)
        Path(log_path).write_text(
            "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8"
        )
    return close, rows


def forward_returns(close: pd.Series, h: int) -> pd.Series:
    return close.shift(-h) / close - 1.0


def flag_window_mask(idx: pd.DatetimeIndex, h: int, flagged: list) -> np.ndarray:
    """True for rows whose event window [t, t+h] contains a flagged date."""
    m = np.zeros(len(idx), dtype=bool)
    if not flagged:
        return m
    for f in flagged:
        left = int(idx.searchsorted(pd.Timestamp(f), "left"))
        right = int(idx.searchsorted(pd.Timestamp(f), "right"))
        m[max(0, left - h):right] = True
    return m


def era_bounds(idx: pd.DatetimeIndex, subperiods: list[dict]) -> list[tuple[str, int, int]]:
    out = []
    for sp in subperiods:
        lo = int(idx.searchsorted(pd.Timestamp(sp["start"]), "left"))
        hi = int(idx.searchsorted(pd.Timestamp(sp["end"]), "right"))
        out.append((sp["label"], lo, hi))
    return out


def nw_edge(close, cond, h, exclude=None, lo=0, hi=None) -> dict:
    """Overlapping-window edge: OLS dummy + Newey-West HAC (maxlags=h)."""
    n = len(close)
    hi = n if hi is None else hi
    y = forward_returns(close, h).to_numpy(dtype=float)
    pos = np.arange(n)
    base = np.isfinite(y) & (pos >= lo) & (pos < hi)
    if exclude is not None:
        base &= ~exclude
    cm = cond.to_numpy(dtype=bool) & base
    n_ev = int(cm.sum())
    res = {"method": "nw_hac", "n_events": n_ev, "n_days": int(base.sum())}
    if n_ev < 10 or base.sum() < 100:
        return {**res, "insufficient": True, "edge": None, "t_stat": None, "p_value": None}
    yv = y[base]
    xv = cm[base].astype(float)
    X = sm.add_constant(xv)
    fit = sm.OLS(yv, X).fit(cov_type="HAC", cov_kwds={"maxlags": int(h)})
    mean_cond = float(yv[xv == 1.0].mean())
    mean_all = float(yv.mean())
    return {
        **res,
        "insufficient": False,
        "edge": mean_cond - mean_all,
        "group_diff": float(fit.params[1]),
        "t_stat": float(fit.tvalues[1]),
        "p_value": float(fit.pvalues[1]),
        "mean_cond": mean_cond,
        "mean_all": mean_all,
    }


def nonoverlap_edge(close, cond, h, exclude=None, lo=0, hi=None) -> dict:
    """Non-overlapping greedy events vs fixed-stride grid baseline, Welch t."""
    n = len(close)
    hi = n if hi is None else hi
    y = forward_returns(close, h).to_numpy(dtype=float)
    pos = np.arange(n)
    valid = np.isfinite(y) & (pos >= lo) & (pos < hi)
    if exclude is not None:
        valid &= ~exclude
    cond_arr = cond.to_numpy(dtype=bool) & valid
    ev: list[int] = []
    prev = -(10**9)
    for t in np.nonzero(cond_arr)[0]:
        if t >= prev + h:
            ev.append(int(t))
            prev = t
    grid: list[int] = []
    t = int(lo)
    while t + h < n and t < hi:
        if valid[t]:
            grid.append(t)
        t += h
    res = {
        "method": "nonoverlap_welch",
        "eff_n": len(ev),
        "n_events": len(ev),
        "n_grid": len(grid),
    }
    if len(ev) < 2 or len(grid) < 2:
        return {**res, "insufficient": True, "edge": None, "t_stat": None, "p_value": None}
    ev_y = y[ev]
    grid_y = y[grid]
    tstat, pval = sps.ttest_ind(ev_y, grid_y, equal_var=False)
    return {
        **res,
        "insufficient": False,
        "edge": float(ev_y.mean() - grid_y.mean()),
        "t_stat": float(tstat),
        "p_value": float(pval),
        "mean_events": float(ev_y.mean()),
        "mean_grid": float(grid_y.mean()),
    }


def _era_edge(close, cond, h, overlap_max, exclude, lo, hi) -> tuple[dict, int]:
    if h < overlap_max:
        st = nw_edge(close, cond, h, exclude=exclude, lo=lo, hi=hi)
        n_ev = st["n_events"]
    else:
        st = nonoverlap_edge(close, cond, h, exclude=exclude, lo=lo, hi=hi)
        n_ev = st["eff_n"]
    return st, n_ev


def run_all(close, conditions: dict, meta: dict, spec: dict) -> dict:
    """Full descriptive edge table: 35 conditions x 7 horizons, eras, FDR, sensitivity."""
    horizons = list(spec["horizons"])
    overlap_max = int(spec["methods"]["overlap_max_days"])
    min_ev = int(spec["stability"]["min_subperiod_events"])
    flagged = [pd.Timestamp(d) for d in spec["exclusions"]["manual_flags"]]
    excl_masks = {h: flag_window_mask(close.index, h, flagged) for h in horizons}
    eras = era_bounds(close.index, spec["subperiods"])

    results: dict = {}
    pvals: list[float] = []
    pkeys: list[tuple[str, int]] = []
    for cid, cond in conditions.items():
        entry = {"role": meta[cid]["tier"], "family": meta[cid]["family"], "horizons": {}}
        for h in horizons:
            excl = excl_masks[h]
            if h < overlap_max:
                overall = nw_edge(close, cond, h, exclude=excl)
            else:
                overall = nonoverlap_edge(close, cond, h, exclude=excl)
            era_rows = []
            signs, sigs = [], 0
            for label, lo, hi in eras:
                st, n_ev = _era_edge(close, cond, h, overlap_max, excl, lo, hi)
                sign, sig = "NA", False
                if not st.get("insufficient", True) and st["edge"] is not None and n_ev >= min_ev:
                    sign = "+" if st["edge"] > 0 else "-"
                    sig = bool(st["p_value"] is not None and st["p_value"] < 0.05)
                    sigs += int(sig)
                era_rows.append(
                    {"label": label, "n_events": int(n_ev), "sign": sign, "significant": sig}
                )
                signs.append(sign)
            stable = bool(
                all(s in ("+", "-") for s in signs)
                and len(set(signs)) == 1
                and sigs >= int(spec["stability"]["min_significant_eras"])
            )
            row = {**overall, "eras": era_rows, "stable": stable}
            entry["horizons"][str(h)] = row
            if row.get("p_value") is not None:
                pvals.append(row["p_value"])
                pkeys.append((cid, h))
        entry["without_exclusion"] = {}
        for h in horizons:
            if h < overlap_max:
                st = nw_edge(close, cond, h, exclude=None)
            else:
                st = nonoverlap_edge(close, cond, h, exclude=None)
            entry["without_exclusion"][str(h)] = {
                "edge": st.get("edge"),
                "t_stat": st.get("t_stat"),
            }
        results[cid] = entry

    qvals = benjamini_hochberg(np.array(pvals, dtype=float))
    for (cid, h), q in zip(pkeys, qvals, strict=True):
        results[cid]["horizons"][str(h)]["fdr_q"] = (
            float(q) if np.isfinite(q) else None
        )
    for cid in results:
        for h in results[cid]["horizons"]:
            results[cid]["horizons"][h].setdefault("fdr_q", None)
    return results
