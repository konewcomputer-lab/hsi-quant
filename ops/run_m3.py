"""M3 runner: full-history descriptive event study over all 35 registry conditions.

Run: uv run python -m ops.run_m3
Writes report/m3-edge-table.json + report/gate-log.jsonl and prints a summary.
Descriptive only: no selection, no beam, test window untouched.
"""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from data import cache
from features.conditions import build_condition
from features.registry import load_registry
from research import event_study
from research.spec import load_spec

OUT_PATH = Path(__file__).resolve().parents[1] / "report" / "m3-edge-table.json"


def main() -> int:
    spec = load_spec()
    registry = load_registry()
    hsi = cache.load_cache("hsi_yf")
    ak = cache.load_cache("hsi_ak")

    close, gate_rows = event_study.gated_close(
        hsi["close"], ak["close"], gate_bp=50.0, log_path=event_study.GATE_LOG_PATH
    )
    cutoff = pd.Timestamp(spec["sample"]["partial_bar_cutoff"])
    close = close[close.index < cutoff]
    high = hsi["high"][hsi.index < cutoff]
    low = hsi["low"][hsi.index < cutoff]
    print(
        f"analysis close: {close.index.min().date()} .. {close.index.max().date()} "
        f"({len(close)} days); gate replacements: {len(gate_rows)}"
    )
    for r in gate_rows:
        print(f"  [GATE] {r['date']} diff={r['diff_bp']}bp -> sina close {r['secondary_close']}")

    conditions = {}
    meta = {}
    for tier in ("primary", "secondary"):
        for e in registry[tier]:
            conditions[e["id"]] = build_condition(e, close, high, low)
            meta[e["id"]] = {"tier": tier, "family": e["family"]}

    results = event_study.run_all(close, conditions, meta, spec)

    out = {
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "spec_version": spec["version"],
        "horizons": spec["horizons"],
        "fdr_family": spec["fdr"]["family"],
        "gate_replacements": gate_rows,
        "exclusion_flags": spec["exclusions"]["manual_flags"],
        "conditions": results,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT_PATH}")

    n_tests = sum(len(c["horizons"]) for c in results.values())
    print(f"family size: {n_tests} tests (35 conditions x 7 horizons)")

    for h in spec["horizons"]:
        rows = []
        for cid, entry in results.items():
            r = entry["horizons"][str(h)]
            if r.get("t_stat") is not None:
                rows.append((abs(r["t_stat"]), cid, entry["role"], r))
        rows.sort(reverse=True)
        stable = sum(1 for _, _, _, r in rows if r["stable"])
        fdr_hits = [cid for _, cid, _, r in rows if (r.get("fdr_q") or 1) < 0.05]
        print(
            f"h={h:3d}: stable={stable:2d}/35  fdr_q<0.05={len(fdr_hits):2d}  "
            f"top |t|: "
            + " | ".join(f"{cid}({t:.2f})" for t, cid, _, _ in rows[:3])
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
