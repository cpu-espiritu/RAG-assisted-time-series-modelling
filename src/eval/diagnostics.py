"""Follow-up checks on results/<run>/scores.csv: where a method fails, and whether its range warns of it.

Added after T2 was scored, so these describe the result and never decide it. Like the summary tables,
everything is worked out within each building first, then the median is taken across buildings.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.eval.summary import bootstrap_median, per_building, pick_days, read_scores

POSITIONS = ("first_day_off", "middle_days", "first_day_back")
ORDINARY_GROUPS = ("near_event", "ordinary_workday", "ordinary_weekend")
BY_BUILDING = ["method", "building"]


def position(scores: pd.DataFrame) -> pd.Series:
    """Where an unusual day sits in its event, "" on ordinary days. A one-day holiday is a first day
    off; the last day off of a longer closure counts as a middle day."""
    first = scores["date"].dt.strftime("%Y-%m-%d") == scores["event_id"]
    back = scores["day_type"] == "workday"
    kind = np.select([~scores["is_unusual"], back, first], ["", "first_day_back", "first_day_off"], "middle_days")
    return pd.Series(kind, index=scores.index)


def near_event(scores: pd.DataFrame, before: int, after: int) -> pd.Series:
    """Ordinary days just before or after an event, where the closure can still affect the forecast."""
    close: set[pd.Timestamp] = set()
    for _, dates in scores[scores["is_unusual"]].groupby("event_id")["date"]:
        close |= set(pd.date_range(dates.min() - pd.Timedelta(days=before), dates.max() + pd.Timedelta(days=after)))
    return scores["date"].isin(close) & ~scores["is_unusual"]


def add_groups(scores: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Put every day in exactly one group, and mark each building's worst days by CRPS."""
    s = scores.copy()
    s["position"] = position(s)
    near = near_event(s, cfg["near_before"], cfg["near_after"])
    s["group"] = np.select(
        [s["is_unusual"], near, s["day_type"] == "weekend"], [s["position"], "near_event", "ordinary_weekend"], "ordinary_workday"
    )
    # Ties go to the earlier date, so every building has exactly its share of worst days.
    order = s.sort_values(["crps", "date"], ascending=[False, True], kind="stable").groupby(BY_BUILDING).cumcount()
    n = s.groupby(BY_BUILDING)["crps"].transform("size")
    s["is_worst"] = order.reindex(s.index) < np.ceil((cfg["worst_share"] * n).round(9))
    return s


# ---------------------------------------------------------------- 1. worst days


def worst_mix(s: pd.DataFrame) -> pd.DataFrame:
    """What the worst days are. lift: how over-represented a group is among them (1 = chance)."""
    picks = {
        "unusual": s["is_unusual"], "ordinary": ~s["is_unusual"],
        **{g: s["group"] == g for g in (*POSITIONS, *ORDINARY_GROUPS)},
    }
    rows = []
    for method, m in s.groupby("method", sort=False):
        for name, pick in picks.items():
            g = m[pick.loc[m.index]]
            of_worst, of_days = g["is_worst"].sum() / m["is_worst"].sum(), len(g) / len(m)
            rows.append(
                {
                    "method": method, "group": name, "n_days": len(g), "n_worst": g["is_worst"].sum(),
                    "share_of_worst": of_worst, "share_of_days": of_days, "lift": of_worst / of_days if of_days else np.nan,
                    "share_in_worst": g["is_worst"].mean(), "n_buildings": g["building"].nunique(),
                    "share_in_worst_median_building": g.groupby("building")["is_worst"].mean().median(),
                }
            )
    return pd.DataFrame(rows)


def _worst_by(s: pd.DataFrame, keys: list) -> pd.DataFrame:
    g = s.groupby(["method", *keys], sort=False)["is_worst"]
    return g.agg(n_days="size", n_worst="sum", share_in_worst="mean").reset_index()


def worst_when(s: pd.DataFrame) -> pd.DataFrame:
    """Worst days by month and by weekday, ordinary and unusual days apart."""
    parts = []
    for name, value in (("month", s["date"].dt.month), ("weekday", s["dow"])):
        parts.append(_worst_by(s.assign(by=name, value=value), ["by", "value", "is_unusual"]))
    return pd.concat(parts).sort_values(["method", "by", "value", "is_unusual"], ignore_index=True)


def worst_dates(s: pd.DataFrame) -> pd.DataFrame:
    """Dates that are bad in many buildings at once point to a site-wide cause. n_days = buildings."""
    t = _worst_by(s, ["date", "dow", "group", "event_id"])
    return t.sort_values(["method", "share_in_worst", "date"], ascending=[True, False, True], ignore_index=True)


# ---------------------------------------------------------------- 2. range against error


def _spearman(x: pd.Series, y: pd.Series) -> float:
    rx, ry = x.rank(), y.rank()
    return float(np.corrcoef(rx, ry)[0, 1]) if rx.nunique() > 1 and ry.nunique() > 1 else np.nan


def range_correlation(s: pd.DataFrame, cfg: dict, boot: dict) -> pd.DataFrame:
    """Rank correlation between a day's range width and its MAE, within each building.

    MAE rather than CRPS, because CRPS already contains the width."""
    width = f"width{cfg['width']}"
    picks = {
        "all": s["is_unusual"].notna(), "ordinary": ~s["is_unusual"],
        "ordinary workdays": ~s["is_unusual"] & (s["day_type"] == "workday"), "unusual": s["is_unusual"],
    }
    rows = []
    for method, m in s.groupby("method", sort=False):
        for name, pick in picks.items():
            groups = m[pick.loc[m.index]].groupby("building")
            r = pd.Series({b: _spearman(g[width], g["mae"]) for b, g in groups if len(g) >= cfg["min_days"]}, dtype=float).dropna()
            lo, hi = bootstrap_median(r, boot["bootstrap"], boot["seed"]) if len(r) else (np.nan, np.nan)
            rows.append(
                {"method": method, "days": name, "n_buildings": len(r), "spearman": r.median(), "lo": lo, "hi": hi, "share_positive": (r > 0).mean()}
            )
    return pd.DataFrame(rows)


def range_fifths(s: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Each building's days split into equal bins by width (0 = narrowest). Error and width are relative
    to the building's own average day, so buildings of any size can be compared."""
    width, cov, n = f"width{cfg['width']}", f"cov{cfg['width']}", cfg["bins"]
    g = s.groupby(BY_BUILDING)
    t = s[BY_BUILDING].copy()
    t["bin"] = ((g[width].rank(method="first") - 1) * n // g[width].transform("size")).astype(int)
    t["rel_width"], t["rel_mae"] = s[width] / g[width].transform("mean"), s["mae"] / g["mae"].transform("mean")
    t["coverage"] = s[cov]
    b = t.groupby([*BY_BUILDING, "bin"], sort=False).mean().reset_index()
    out = b.groupby(["method", "bin"], sort=False)[["rel_width", "rel_mae", "coverage"]].median().reset_index()
    return out.sort_values(["method", "bin"], ignore_index=True)


def range_widening(pb: pd.DataFrame, cfg: dict, boot: dict) -> pd.DataFrame:
    """Unusual / ordinary, for width and for error: does the range grow as much as the error does?"""
    rows = []
    for method, m in pb.groupby("method", sort=False):
        row = {"method": method}
        for name, col in (("width", f"width{cfg['width']}"), ("mae", "mae")):
            wide = m.pivot(index="building", columns="days", values=col).dropna()
            r = wide["unusual"] / wide["ordinary"]
            lo, hi = bootstrap_median(r, boot["bootstrap"], boot["seed"])
            row |= {"n_buildings": len(r), f"{name}_ratio": r.median(), f"{name}_lo": lo, f"{name}_hi": hi}
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- 3. position in the closure


def position_tables(s: pd.DataFrame, pb: pd.DataFrame, boot: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """CRPS / the same building's ordinary-day CRPS: by position (all events, then each), and by date."""
    ordinary = pb[pb["days"] == "ordinary"].set_index(BY_BUILDING)["crps"].rename("ordinary")
    u = s[s["is_unusual"]].join(ordinary, on=BY_BUILDING)
    rows = []
    for event, e in [("all", u), *u.groupby("event_id")]:
        for (method, pos), g in e.groupby(["method", "position"], sort=False):
            r = g.groupby("building")["crps"].mean() / g.groupby("building")["ordinary"].first()
            r = r.dropna()
            lo, hi = bootstrap_median(r, boot["bootstrap"], boot["seed"])
            rows.append(
                {"event_id": event, "method": method, "position": pos, "n_events": g["event_id"].nunique(),
                 "n_buildings": len(r), "n_building_days": len(g), "ratio": r.median(), "lo": lo, "hi": hi}
            )
    u["ratio"] = u["crps"] / u["ordinary"]
    dates = u.groupby(["method", "event_id", "date", "position"], sort=False)["ratio"].agg(n_buildings="count", ratio="median")
    return pd.DataFrame(rows), dates.reset_index().sort_values(["method", "date"], ignore_index=True)


# ---------------------------------------------------------------- 4. percentage error


def percentage_error(s: pd.DataFrame, boot: dict) -> pd.DataFrame:
    """Total error / total load per building. Shares are 0-1; a building with no load has none."""
    hours = s[BY_BUILDING + ["is_unusual"]].assign(
        load=s["mean_load"] * s["n_hours"], err=s["mae"] * s["n_hours"], crps=s["crps"] * s["n_hours"], hours=s["n_hours"]
    )
    parts = {}
    for kind in ("ordinary", "unusual"):
        t = pick_days(hours, kind).groupby(BY_BUILDING, sort=False)[["load", "err", "crps", "hours"]].sum()
        total = t["load"].where(t["load"] > 0)
        parts[kind] = pd.DataFrame({"mean_load": t["load"] / t["hours"], "pct": t["err"] / total, "pct_crps": t["crps"] / total})
    both = parts["ordinary"].join(parts["unusual"], how="inner", lsuffix="_ordinary", rsuffix="_unusual")
    rows = []
    for method in s["method"].unique():
        b = both.loc[method]
        ok = b.dropna()
        row = {"method": method, "n_buildings": len(ok), "n_left_out": len(b) - len(ok), **ok.median()}
        row["load_ratio"] = (ok["mean_load_unusual"] / ok["mean_load_ordinary"]).median()
        for col in ("pct", "pct_crps"):
            r = ok[f"{col}_unusual"] / ok[f"{col}_ordinary"]
            lo, hi = bootstrap_median(r, boot["bootstrap"], boot["seed"])
            row |= {f"{col}_ratio": r.median(), f"{col}_ratio_lo": lo, f"{col}_ratio_hi": hi}
            for kind in ("ordinary", "unusual"):
                row[f"{col}_{kind}_lo"], row[f"{col}_{kind}_hi"] = bootstrap_median(ok[f"{col}_{kind}"], boot["bootstrap"], boot["seed"])
        rows.append(row)
    return pd.DataFrame(rows)


def write_diagnostics(out: Path, cfg: dict, boot: dict) -> dict[str, pd.DataFrame]:
    """cfg: the `diagnostics` config section. boot: the section holding `bootstrap` and `seed`."""
    scores = read_scores(out / "scores.csv")
    s, pb = add_groups(scores, cfg), per_building(scores)
    by_position, by_date = position_tables(s, pb, boot)
    keep = ["method", "building", "date", "dow", "day_type", "group", "event_id", "mean_load", "mae", "crps"]
    tables = {
        "worst_mix": worst_mix(s),
        "worst_when": worst_when(s),
        "worst_dates": worst_dates(s),
        "worst_days": s.loc[s["is_worst"], keep].sort_values(["method", "building", "crps"], ascending=[True, True, False]),
        "range_correlation": range_correlation(s, cfg, boot),
        "range_fifths": range_fifths(s, cfg),
        "range_widening": range_widening(pb, cfg, boot),
        "position": by_position,
        "position_dates": by_date,
        "percentage_error": percentage_error(s, boot),
    }
    for name, table in tables.items():
        table.to_csv(out / f"{name}.csv", index=False)
    return tables
