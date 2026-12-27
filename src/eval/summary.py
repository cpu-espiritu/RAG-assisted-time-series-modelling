"""Turn results/<run>/scores.csv into summary tables.

Each building is averaged first and the median taken across buildings, so big buildings and
buildings with more usable days don't dominate. The CIs resample buildings. All buildings share one
campus and the same few holidays, so the CIs understate the real uncertainty.
"""

from __future__ import annotations

from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from src.eval.metrics import INTERVALS

DAY_KINDS = ("all", "ordinary", "unusual")
MEAN_COLS = ["mae", "crps"] + [f"{m}{p}" for p in INTERVALS for m in ("cov", "width", "winkler")]


def read_scores(path: str | Path) -> pd.DataFrame:
    return pd.read_csv(path, parse_dates=["date"], keep_default_na=False, na_values=["nan", "NaN"])


def pick_days(scores: pd.DataFrame, kind: str) -> pd.DataFrame:
    if kind == "all":
        return scores
    return scores[scores["is_unusual"] == (kind == "unusual")]


def bootstrap_median(values: np.ndarray, n: int, seed: int) -> tuple[float, float]:
    """95% interval for the median across buildings."""
    values = np.asarray(values, dtype=float)
    draws = np.random.default_rng(seed).choice(values, size=(n, len(values)))
    lo, hi = np.percentile(np.median(draws, axis=1), [2.5, 97.5])
    return float(lo), float(hi)


def per_building(scores: pd.DataFrame) -> pd.DataFrame:
    """Mean score per method x day kind x building. NRMSE and NCRPS divide by the building's mean
    load over all its pilot days, the same number for every method and day kind."""
    load = scores.groupby("building")["mean_load"].mean()
    parts = []
    for kind in DAY_KINDS:
        g = pick_days(scores, kind).groupby(["method", "building"], sort=False)
        t = g[MEAN_COLS].mean()
        size = t.index.get_level_values("building").map(load).to_numpy()
        t["nrmse"] = np.sqrt(g["sq_err"].mean()) / size
        t["ncrps"] = t["crps"] / size
        parts.append(t.reset_index().assign(days=kind))
    return pd.concat(parts, ignore_index=True)


def summary_table(scores: pd.DataFrame, pb: pd.DataFrame, n_boot: int, seed: int) -> pd.DataFrame:
    rows = []
    for method in scores["method"].unique():
        for kind in DAY_KINDS:
            s = pick_days(scores[scores["method"] == method], kind)
            b = pb[(pb["method"] == method) & (pb["days"] == kind)]
            lo, hi = bootstrap_median(b["crps"], n_boot, seed)
            rows.append(
                {
                    "method": method, "days": kind, "n_buildings": len(b), "n_dates": s["date"].nunique(),
                    "n_events": s.loc[s["event_id"] != "", "event_id"].nunique(), "n_building_days": len(s),
                    "crps": b["crps"].median(), "crps_lo": lo, "crps_hi": hi,
                    **b[["ncrps", "mae", "nrmse", *MEAN_COLS[2:]]].median(),
                }
            )
    return pd.DataFrame(rows)


def ratio_table(pb: pd.DataFrame) -> pd.DataFrame:
    """Unusual / ordinary CRPS within each building, so building size cancels out."""
    wide = pb.pivot(index=["method", "building"], columns="days", values="crps").dropna()
    wide["ratio"] = wide["unusual"] / wide["ordinary"]
    return wide[["ordinary", "unusual", "ratio"]].reset_index()


def t2_table(pb: pd.DataFrame, ratios: pd.DataFrame, chronos: list[str], cfg: dict) -> pd.DataFrame:
    """The T2 decision. The best Chronos-2 is chosen on all days, not on the ratio being tested."""
    crps = pb[pb["days"] == "all"].groupby("method")["crps"].median()
    best = crps[chronos].idxmin()
    rows = []
    for method in pb["method"].unique():
        r = ratios.loc[ratios["method"] == method, "ratio"]
        lo, hi = bootstrap_median(r, cfg["bootstrap"], cfg["seed"])
        rows.append(
            {
                "method": method, "crps_all_days": crps[method], "best_chronos2": method == best,
                "median_ratio": r.median(), "ratio_lo": lo, "ratio_hi": hi,
                "share_buildings_over_min": (r >= cfg["min_ratio"]).mean(), "min_ratio": cfg["min_ratio"],
                "passes": bool(r.median() >= cfg["min_ratio"]),
            }
        )
    return pd.DataFrame(rows)


def event_table(scores: pd.DataFrame, pb: pd.DataFrame) -> pd.DataFrame:
    """Each event against the same buildings' ordinary days: shows if one event drives the result."""
    u = pick_days(scores, "unusual").groupby(["method", "event_id", "building"])["crps"].mean().reset_index()
    ordinary = pb[pb["days"] == "ordinary"].set_index(["method", "building"])["crps"].rename("ordinary")
    u = u.join(ordinary, on=["method", "building"])
    u["ratio"] = u["crps"] / u["ordinary"]
    g = u.groupby(["method", "event_id"], sort=False)
    return g.agg(n_buildings=("building", "size"), crps=("crps", "median"), ratio=("ratio", "median")).reset_index()


def wilcoxon_table(pb: pd.DataFrame) -> pd.DataFrame:
    """Paired test on per-building CRPS for each pair of methods. Below-zero diff: `a` is better.

    p-values are not corrected for the number of pairs, and treat buildings as independent."""
    from scipy.stats import wilcoxon

    rows = []
    for kind in DAY_KINDS:
        wide = pb[pb["days"] == kind].pivot(index="building", columns="method", values="crps").dropna()
        for a, b in combinations(pb["method"].unique(), 2):
            d = wide[a] - wide[b]
            p = 1.0 if (d == 0).all() else wilcoxon(d).pvalue
            rows.append(
                {
                    "days": kind, "a": a, "b": b, "n_buildings": len(d),
                    "median_diff_pct": (100 * d / wide[b]).median(), "share_a_better": (d < 0).mean(), "p": p,
                }
            )
    return pd.DataFrame(rows)


def write_summaries(out: Path, chronos: list[str], cfg: dict) -> dict[str, pd.DataFrame]:
    """Read scores.csv back from disk, write every summary table next to it and return them."""
    scores = read_scores(out / "scores.csv")
    pb = per_building(scores)
    ratios = ratio_table(pb)
    tables = {
        "summary": summary_table(scores, pb, cfg["bootstrap"], cfg["seed"]),
        "t2": t2_table(pb, ratios, chronos, cfg),
        "ratios": ratios,
        "events": event_table(scores, pb),
        "wilcoxon": wilcoxon_table(pb),
    }
    for name, table in tables.items():
        table.to_csv(out / f"{name}.csv", index=False)
    return tables
