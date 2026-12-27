"""Run every method in a config on the same windows, score them the same way, write results/.

CLI:  python3 -m src.run configs/pilot.yaml [--limit N]     forecast, score, summarise, plot
      python3 -m src.run configs/pilot.yaml --report-only   redo tables and plots from saved scores

--limit takes N evenly spaced windows and writes to <out>_limit, for timing and checking only.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.data import build_dataset
from src.data.loader import ROOT
from src.data.pilot import PilotData, pilot_windows
from src.eval.diagnostics import write_diagnostics
from src.eval.metrics import pit_counts, score_days
from src.eval.summary import write_summaries

KEYS = ["building", "date", "dow", "day_type", "is_bank_holiday", "is_unusual", "event_id"]


def forecast(method: dict, data: PilotData, cfg: dict, pipeline) -> np.ndarray:
    """Only the inputs and the calendar are passed on: a method never receives data.truth."""
    X, index, levels = data.inputs.X, data.inputs.index, cfg["quantiles"]
    if method["model"] == "seasonal_naive":
        from src.models.seasonal_naive import seasonal_naive

        return seasonal_naive(X, levels)
    if method["model"] == "chronos2":
        from src.models.chronos2 import chronos2

        return chronos2(
            pipeline, X, index["issue_time"], levels, history_hours=method["history_hours"],
            nonworking=data.days["is_nonworking"] if method["calendar"] else None,
            batch_size=cfg["chronos2"]["batch_size"],
        )
    raise ValueError(f"unknown model {method['model']!r}")


def tidy(q: np.ndarray) -> np.ndarray:
    """The same clean-up for every method: quantiles in order, and no negative electricity use."""
    return np.maximum(np.sort(q, axis=-1), 0.0)


def run(cfg: dict, data: PilotData, out: Path, pipeline=None) -> None:
    (out / "forecasts").mkdir(parents=True, exist_ok=True)
    index, y = data.truth.index, data.truth.Y_true
    levels = np.asarray(cfg["quantiles"])
    np.savez_compressed(
        out / "forecasts" / "truth.npz", y=y, levels=levels,
        building=index["building"].to_numpy(str), date=index["date"].to_numpy("datetime64[D]"),
    )
    scores, pit, timing = [], [], []
    for method in cfg["methods"]:
        t0 = time.perf_counter()
        q = tidy(forecast(method, data, cfg, pipeline))
        seconds = time.perf_counter() - t0
        print(f"{method['name']}: {len(q)} forecasts in {seconds:.1f} s", flush=True)
        np.savez_compressed(out / "forecasts" / f"{method['name']}.npz", q=q.astype(np.float32))
        day = pd.concat([index[KEYS].reset_index(drop=True), score_days(y, q, levels)], axis=1)
        day.insert(0, "method", method["name"])
        scores.append(day)
        timing.append({"method": method["name"], "n": len(q), "seconds": seconds, "ms_per_forecast": 1e3 * seconds / len(q)})
        unusual = index["is_unusual"].to_numpy(bool)
        for kind, m in {"ordinary": ~unusual, "unusual": unusual}.items():
            for i, count in enumerate(pit_counts(y[m], q[m])):
                pit.append({"method": method["name"], "days": kind, "bin": i, "hours": count})
    pd.concat(scores).to_csv(out / "scores.csv", index=False)
    pd.DataFrame(pit).to_csv(out / "pit.csv", index=False)
    pd.DataFrame(timing).to_csv(out / "timing.csv", index=False)


def report(cfg: dict, out: Path, plots: bool = True) -> dict[str, pd.DataFrame]:
    chronos = [m["name"] for m in cfg["methods"] if m["model"] == "chronos2"]
    tables = write_summaries(out, chronos, cfg["t2"])
    tables |= write_diagnostics(out, cfg["diagnostics"], cfg["t2"])
    if plots:
        from src.eval.plots import make_plots

        make_plots(out)
    return tables


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Forecast, score and report every method in a config.")
    ap.add_argument("config")
    ap.add_argument("--limit", type=int, help="only N evenly spaced windows, written to <out>_limit")
    ap.add_argument("--report-only", action="store_true", help="redo tables and plots from saved scores")
    args = ap.parse_args(argv)
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    out = ROOT / (cfg["out"] + ("_limit" if args.limit else ""))

    if not args.report_only:
        data = pilot_windows(build_dataset(ROOT / cfg["data"]), cfg)
        if args.limit:
            pick = np.unique(np.linspace(0, len(data.inputs.X) - 1, args.limit).astype(int))
            data = data.take(pick)
        pipeline = None
        if any(m["model"] == "chronos2" for m in cfg["methods"]):
            from src.models.chronos2 import load_pipeline

            pipeline = load_pipeline(cfg["chronos2"])
        run(cfg, data, out, pipeline)

    tables = report(cfg, out)
    with pd.option_context("display.width", 200, "display.max_columns", 30, "display.precision", 3):
        for name in ("summary", "t2", "events"):
            print(f"\n{name}\n{tables[name].to_string(index=False)}")


if __name__ == "__main__":
    main()
