"""M1 integrity report generator (plan-v1.1 §2, §8, §9).

Run: uv run python -m ops.m1_integrity
Reads the parquet cache (refresh via ops.update_data), writes
report/m1-integrity.json, prints a compact summary used to author m1-report.md.
"""

import json
import platform
import sys
from datetime import UTC, datetime
from importlib import metadata as im
from pathlib import Path

import numpy as np
import pandas as pd

from data import cache, integrity, short_leg, tr_proxy
from data import calendar as cal

OUT_PATH = Path(__file__).resolve().parents[1] / "report" / "m1-integrity.json"

CACHE_ORDER = ["hsi_yf", "hsi_stooq", "hsi_ak", "tr2800_yf", "inv7300_yf", "inv7500_yf"]
INV_ORDER = ["inv7300_yf", "inv7500_yf"]


def _load_frames() -> dict[str, pd.DataFrame]:
    frames: dict[str, pd.DataFrame] = {}
    manifest = cache.load_manifest().get("files", {})
    for name in CACHE_ORDER:
        if name not in manifest:
            continue
        try:
            frames[name] = cache.load_cache(name)
        except FileNotFoundError:
            continue
    return frames


def _toolchain() -> dict:
    pkgs = ["pandas", "numpy", "pyarrow", "statsmodels", "scipy", "matplotlib", "yfinance"]
    return {
        "python": platform.python_version(),
        "python_impl": platform.python_implementation(),
        "os": f"{platform.system()} {platform.release()}",
        "packages": {p: im.version(p) for p in pkgs},
    }


def _json_default(o):
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.integer):
        return int(o)
    return str(o)


def main() -> int:
    out: dict = {
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "toolchain": _toolchain(),
    }
    frames = _load_frames()
    manifest = cache.load_manifest().get("files", {})

    out["coverage"] = {}
    out["integrity"] = {}
    out["open_quality"] = {}
    for name, df in frames.items():
        meta = manifest.get(name, {})
        out["coverage"][name] = {
            "source": meta.get("source"),
            "symbol": meta.get("symbol"),
            "rows": int(len(df)),
            "start": str(df.index.min().date()),
            "end": str(df.index.max().date()),
            "written_utc": meta.get("written_utc"),
        }
        out["integrity"][name] = integrity.ohlc_integrity(df)
        out["open_quality"][name] = integrity.open_quality(df)

    hsi_y = frames.get("hsi_yf")
    secondary_name = (
        "hsi_stooq" if "hsi_stooq" in frames else ("hsi_ak" if "hsi_ak" in frames else None)
    )
    hsi_2 = frames.get(secondary_name) if secondary_name else None
    if hsi_y is not None:
        cal_y = cal.build_calendar(hsi_y.index)
        gaps = cal.weekday_gaps(cal_y)
        runs = cal.gap_runs(gaps)
        top = runs.nlargest(8, "days") if len(runs) else runs
        out["calendar"] = {
            "primary": "hsi_yf",
            "trading_days": int(len(cal_y)),
            "weekday_gap_days": int(len(gaps)),
            "gap_runs_total": int(len(runs)),
            "gap_runs_longest": [
                {"start": str(r["start"]), "end": str(r["end"]), "days": int(r["days"])}
                for _, r in top.iterrows()
            ],
        }
        if hsi_2 is not None:
            cal_2 = cal.build_calendar(hsi_2.index)
            only_2, _ = cal.diff_calendars(cal_2, cal_y)
            in_range = only_2[(only_2 >= cal_y.min()) & (only_2 <= cal_y.max())]
            out["calendar"][f"secondary_{secondary_name}_has_yf_missing_days"] = int(len(in_range))
            out["calendar"][f"secondary_{secondary_name}_has_yf_missing_dates"] = [
                str(d.date()) for d in in_range[:20]
            ]

    if hsi_y is not None:
        # §8 S1 t+1-open realism: open == prev close smells like backfill; count by decade
        prev = hsi_y["close"].shift(1)
        eq = (hsi_y["open"] == prev) & prev.notna()
        grp = eq.groupby(eq.index.year // 10 * 10).agg(["sum", "count"])
        out["open_backfill_by_decade"] = {
            f"{int(k)}s": {"open_eq_prev_close": int(v["sum"]), "days": int(v["count"])}
            for k, v in grp.iterrows()
        }

    if hsi_y is not None and hsi_2 is not None:
        out[f"source_diff_yf_vs_{secondary_name}_close"] = integrity.source_diff(
            hsi_y, hsi_2, col="close"
        )
        # per-day reconciliation: flag dates where the two index sources disagree
        common = hsi_y.index.intersection(hsi_2.index)
        rel = (hsi_y.loc[common, "close"] - hsi_2.loc[common, "close"]).abs() / hsi_2.loc[
            common, "close"
        ]
        big = rel[rel > 0.005]
        out["reconciliation_flags"] = {
            "common_days": int(len(common)),
            "gt_50bp_days": int(len(big)),
            "dates": [
                {"date": str(d.date()), "rel_diff_bp": round(float(v) * 1e4, 2)}
                for d, v in big.items()
            ],
        }

    tr = frames.get("tr2800_yf")
    if tr is not None:
        adj = tr["adj_close"]
        first_valid = adj.first_valid_index()
        out["tr2800"] = {
            "rows": int(len(tr)),
            "start": str(tr.index.min().date()),
            "end": str(tr.index.max().date()),
            "adj_close_first_valid": str(first_valid.date()) if first_valid is not None else None,
        }
        m = adj.notna() & tr["close"].notna()
        r_adj = adj.pct_change()
        r_raw = tr["close"].pct_change()
        div = r_adj - r_raw
        big = div[div > 0.001]
        eqmask = adj == tr["close"]
        out["tr2800"]["adj_close_eq_close_days"] = int(eqmask.sum())
        out["tr2800"]["distribution_like_days_gt10bp"] = int(len(big))
        out["tr2800"]["first_distribution_like_date"] = (
            str(big.index.min().date()) if len(big) else None
        )
        if hsi_y is not None:
            common = hsi_y.index.intersection(tr.index)
            if len(common) > 250:
                ra = hsi_y.loc[common, "close"].pct_change()
                rb = tr.loc[common, "adj_close"].pct_change()
                mm = ra.notna() & rb.notna()
                out["tr2800"]["daily_corr_vs_hsi"] = round(float(ra[mm].corr(rb[mm])), 4)
        if first_valid is not None:
            out["join_policy"] = {
                "switch_to_2800_adjusted": str(first_valid.date()),
                "pre_switch_benchmark": (
                    f"synthetic TR @ {tr_proxy.YIELD_DEFAULT:.1%}/yr, labeled "
                    "(pending Qoder confirmation of the yield assumption)"
                ),
            }

    inv_name = next((n for n in INV_ORDER if n in frames), None)
    if inv_name is not None:
        inv = frames[inv_name]
        adj = inv["adj_close"]
        m = adj.notna()
        close_col = "adj_close" if (m.any() and (adj[m] != inv.loc[m, "close"]).any()) else "close"
        out["inverse_ref"] = {
            "cache": inv_name,
            "symbol": manifest.get(inv_name, {}).get("symbol"),
            "rows": int(len(inv)),
            "start": str(inv.index.min().date()),
            "end": str(inv.index.max().date()),
            "price_col_used": close_col,
        }
        if hsi_y is not None and close_col is not None:
            # returns computed INSIDE the aligned common-date frame so both legs
            # span identical calendar gaps (typhoon/half-day closures are excluded
            # symmetrically; ETF-only phantom dates never enter the frame)
            common = hsi_y.index.intersection(inv.index)
            ra = hsi_y["close"].loc[common].pct_change()
            rb = inv[close_col].loc[common].pct_change()
            m = ra.notna() & rb.notna()
            x, y = -ra[m], rb[m]
            if len(x) > 250:
                beta = float(np.polyfit(x.to_numpy(), y.to_numpy(), 1)[0])
                corr = float(np.corrcoef(x.to_numpy(), y.to_numpy())[0, 1])
                drag_ann = float((y - x).mean() * short_leg.TRADING_DAYS)
                fee_d = short_leg.FEE_M1_SNAPSHOT / short_leg.TRADING_DAYS
                synth_nav = (1.0 - ra[m] - fee_d).cumprod()
                act_nav = (1.0 + rb[m]).cumprod()
                yrs = y.index.year
                sub: dict = {}
                buckets = (
                    (None, 2019, "to2019"),
                    (2020, 2022, "2020_2022"),
                    (2023, None, "2023plus"),
                )
                for lo, hi, key in buckets:
                    mask = pd.Series(True, index=y.index)
                    if lo is not None:
                        mask &= yrs >= lo
                    if hi is not None:
                        mask &= yrs <= hi
                    if int(mask.sum()) > 60:
                        drag_sub = float((y[mask] - x[mask]).mean() * short_leg.TRADING_DAYS)
                        sub[key] = round(drag_sub, 5)
                out["short_leg_empirical"] = {
                    "reference": inv_name,
                    "window_start": str(x.index.min().date()),
                    "window_end": str(x.index.max().date()),
                    "window_days": int(len(x)),
                    "beta_vs_minus_hsi": round(beta, 4),
                    "corr_vs_minus_hsi": round(corr, 4),
                    "realized_annualized_drag": round(drag_ann, 5),
                    "drag_subperiods": sub,
                    "pre_registered_band": ["1.0%", "1.5%"],
                    "in_band": bool(
                        -short_leg.FEE_ANNUAL_BAND_M1[1]
                        <= drag_ann
                        <= -short_leg.FEE_ANNUAL_BAND_M1[0]
                    ),
                    "synth_default_fee_nav_final": round(float(synth_nav.iloc[-1]), 4),
                    "actual_nav_final": round(float(act_nav.iloc[-1]), 4),
                    "synth_vs_actual_final_ratio": round(
                        float(synth_nav.iloc[-1] / act_nav.iloc[-1]), 4
                    ),
                }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(
        json.dumps(out, indent=2, ensure_ascii=False, default=_json_default), encoding="utf-8"
    )
    print(f"wrote {OUT_PATH}")
    sections = (
        ["coverage", "calendar", "open_backfill_by_decade", "reconciliation_flags"]
        + [k for k in out if k.startswith("source_diff")]
        + ["tr2800", "join_policy", "inverse_ref", "short_leg_empirical"]
    )
    for section in sections:
        if section in out:
            print(f"== {section} ==")
            print(json.dumps(out[section], indent=1, ensure_ascii=False, default=_json_default))
    return 0


if __name__ == "__main__":
    sys.exit(main())
