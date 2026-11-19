"""m1b: 3-year headline baseline backtests (user directive 2026-11-19).

Run: uv run python -m ops.run_m1b
- window: last 3 years of the aligned ^HSI x 2800.HK calendar; the intraday
  partial cache bar 2026-11-19 (written 14:32 HKT, pre-close) is excluded
- signals warm up on full history; entries restricted to the window
- 6 pre-registered main-indicator strategies x long-flat/long-short x
  S1/S2/S3/L (fixed horizons on the plan §4 grid: 5/20/120/250)
- S1 also runs in t+1 close mode as the §5 execution sensitivity
- costs 0.1% per side; short leg = §9 mechanistic -1x (fee 1.25%/yr default)
- benchmarks: ^HSI buy-hold (price) + 2800.HK adjusted buy-hold (TR)
Writes report/m1b-3yr-metrics.json and prints a compact summary.
"""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from backtest import baselines
from backtest.engine import perf_metrics, run_baseline
from data import cache

OUT_PATH = Path(__file__).resolve().parents[1] / "report" / "m1b-3yr-metrics.json"

HORIZONS = {"S1": 5, "S2": 20, "S3": 120, "L": 250}
MODES = {"long_flat": True, "long_short": False}
COST_SIDE = 0.001
SHORT_FEE_ANNUAL = 0.0125
PARTIAL_BAR_CUTOFF = "2026-11-19"  # M1 finding: cache written 14:32 HKT, pre-close


def _aligned() -> pd.DataFrame:
    hsi = cache.load_cache("hsi_yf")
    tr = cache.load_cache("tr2800_yf")
    common = hsi.index.intersection(tr.index)
    a = pd.DataFrame(
        {
            "hsi_open": hsi.loc[common, "open"],
            "hsi_close": hsi.loc[common, "close"],
            "tr_open": tr.loc[common, "open"],
            "tr_close": tr.loc[common, "adj_close"],
        }
    )
    return a[a.index < pd.Timestamp(PARTIAL_BAR_CUTOFF)]


def main() -> int:
    a = _aligned()
    end = a.index.max()
    start_ts = end - pd.DateOffset(years=3)
    w_start = a.index[a.index >= start_ts][0]
    print(f"window: {w_start.date()} .. {end.date()} ({(a.index >= w_start).sum()} days)")

    out: dict = {
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "window": {
            "start": str(w_start.date()),
            "end": str(end.date()),
            "note": f"intraday partial bar {PARTIAL_BAR_CUTOFF} excluded (M1: written pre-close)",
        },
        "config": {
            "cost_side": COST_SIDE,
            "short_fee_annual_default": SHORT_FEE_ANNUAL,
            "short_fee_m1_empirical_anchor": -0.0253,
            "horizons": HORIZONS,
            "long_leg": "2800.HK adjusted close",
            "short_leg": "mechanistic -1x daily reset on ^HSI (plan §9)",
            "signals_on": "^HSI price close",
        },
    }

    out["benchmarks"] = {}
    for name, col in (("hsi_buyhold", "hsi_close"), ("tr2800_buyhold", "tr_close")):
        s = a[col].loc[w_start:end]
        out["benchmarks"][name] = perf_metrics(s.pct_change().dropna().to_numpy())

    results: dict = {}
    for sname, fn in baselines.STRATEGIES.items():
        trig_l, trig_s = fn(a["hsi_close"])
        per_mode: dict = {}
        for mname, long_flat in MODES.items():
            per_bucket: dict = {}
            for bname, horizon in HORIZONS.items():
                per_bucket[bname] = run_baseline(
                    trig_l,
                    trig_s,
                    long_flat,
                    horizon,
                    exec_open=(bname == "S1"),
                    long_open=a["tr_open"],
                    long_close=a["tr_close"],
                    ref_open=a["hsi_open"],
                    ref_close=a["hsi_close"],
                    cost_side=COST_SIDE,
                    short_fee_annual=SHORT_FEE_ANNUAL,
                    window_start=w_start,
                    window_end=end,
                )
            per_bucket["S1_close_sens"] = run_baseline(
                trig_l,
                trig_s,
                long_flat,
                HORIZONS["S1"],
                exec_open=False,
                long_open=a["tr_open"],
                long_close=a["tr_close"],
                ref_open=a["hsi_open"],
                ref_close=a["hsi_close"],
                cost_side=COST_SIDE,
                short_fee_annual=SHORT_FEE_ANNUAL,
                window_start=w_start,
                window_end=end,
            )
            per_mode[mname] = per_bucket
        results[sname] = per_mode
        print(f"done: {sname}")
    out["strategies"] = results

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT_PATH}")

    print("== benchmarks ==")
    print(json.dumps(out["benchmarks"], indent=1))
    for sname, per_mode in results.items():
        for mname, per_bucket in per_mode.items():
            for bname, m in per_bucket.items():
                flag = " LOW-CONF" if m["low_confidence"] else ""
                print(
                    f"{sname:16s} {mname:10s} {bname:13s} "
                    f"tot={m['total_return']:+7.2%} dd={m['maxdd']:+7.2%} "
                    f"shp={m['sharpe']} pf={m['profit_factor']} "
                    f"n={m['n_trades']:3d} win={m['win_rate']} expo={m['exposure']}{flag}"
                )
    return 0


if __name__ == "__main__":
    sys.exit(main())
