"""Report plots, drawn only from the files in results/<run>/."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.eval.metrics import INTERVALS
from src.eval.summary import read_scores

BLUE, ORANGE, GREY = "#257de0", "#f47230", "#666666"
COLOR = {"ordinary": BLUE, "unusual": ORANGE}
MARKER = {"ordinary": "o", "unusual": "D"}  # shape as well as colour, for greyscale printing
LABEL = {
    "seasonal_naive": "Seasonal naive",
    "chronos2_168": "Chronos-2, 168 h",
    "chronos2_168_cal": "Chronos-2, 168 h + calendar",
    "chronos2_672": "Chronos-2, 672 h",
    "chronos2_672_cal": "Chronos-2, 672 h + calendar",
}
STYLE = {
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#e6e6e6",
    "axes.axisbelow": True, "axes.titlelocation": "left", "axes.edgecolor": GREY, "font.size": 10,
    "legend.frameon": False, "figure.dpi": 100, "savefig.dpi": 200,
}


def _label(method: str) -> str:
    return LABEL.get(method, method)


def _save(fig, out: Path, name: str) -> None:
    fig.savefig(out / "plots" / f"{name}.png")
    plt.close(fig)


def _method_axis(ax, methods: list[str]) -> None:
    ax.set_yticks(range(len(methods)), [_label(m) for m in methods])
    ax.set_ylim(len(methods) - 0.5, -0.5)
    ax.grid(axis="y", visible=False)


def plot_crps(out: Path) -> None:
    s = pd.read_csv(out / "summary.csv")
    methods = list(s["method"].unique())
    fig, ax = plt.subplots(figsize=(8, 3.8), layout="constrained")
    for kind, dy in (("ordinary", -0.14), ("unusual", 0.14)):
        t = s[s["days"] == kind].set_index("method").loc[methods]
        ax.errorbar(
            t["crps"], np.arange(len(methods)) + dy, xerr=[t["crps"] - t["crps_lo"], t["crps_hi"] - t["crps"]],
            fmt=MARKER[kind], ms=7, lw=2, color=COLOR[kind], label=f"{kind.capitalize()} days",
        )
        for i, v in enumerate(t["crps"]):
            ax.annotate(f"{v:.2f}", (v, i + dy), (0, 7 if dy < 0 else -14), textcoords="offset points", ha="center", fontsize=8, color="#333333")
    _method_axis(ax, methods)
    ax.set_xlim(left=0)
    ax.set_xlabel("CRPS (kWh), median across buildings with 95% CI. Lower is better")
    ax.set_title("Forecast error on ordinary and unusual days", pad=26)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1), ncols=2, borderaxespad=0.2)
    _save(fig, out, "crps_by_method")


def plot_ratios(out: Path) -> None:
    r, t2 = pd.read_csv(out / "ratios.csv"), pd.read_csv(out / "t2.csv").set_index("method")
    methods = list(t2.index)
    rng = np.random.default_rng(0)  # vertical jitter only
    fig, ax = plt.subplots(figsize=(8, 3.8), layout="constrained")
    for i, m in enumerate(methods):
        v = r.loc[r["method"] == m, "ratio"]
        ax.scatter(v, i + rng.uniform(-0.2, 0.2, len(v)), s=18, color=BLUE, alpha=0.35, lw=0, label="One building" if i == 0 else None)
        ax.plot([t2.loc[m, "median_ratio"]] * 2, [i - 0.3, i + 0.3], color="#222222", lw=2.5, label="Median" if i == 0 else None)
    line = t2["min_ratio"].iloc[0]
    ax.axvline(line, color=ORANGE, lw=1.5, ls="--", label=f"T2 threshold ({line:g})")
    ax.axvline(1, color=GREY, lw=1)
    ax.set_xscale("log", base=2)
    ax.xaxis.set_major_formatter(lambda x, _: f"{x:g}x")
    _method_axis(ax, methods)
    ax.set_xlabel("CRPS on unusual days / CRPS on ordinary days (log scale)")
    ax.set_title("How much harder unusual days are, per building", pad=26)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1), ncols=3, borderaxespad=0.2)
    _save(fig, out, "ratio_by_building")


def plot_events(out: Path) -> None:
    e, t2 = pd.read_csv(out / "events.csv"), pd.read_csv(out / "t2.csv")
    best = t2.loc[t2["best_chronos2"], "method"].iloc[0]
    events = sorted(e["event_id"].unique())
    fig, ax = plt.subplots(figsize=(8, 3.8), layout="constrained")
    for m, dx, color, marker in ((best, -0.1, BLUE, "o"), ("seasonal_naive", 0.1, GREY, "s")):
        t = e[e["method"] == m].set_index("event_id").reindex(events)
        ax.plot(np.arange(len(events)) + dx, t["ratio"], marker, ms=8, color=color, label=_label(m))
        for i, v in enumerate(t["ratio"]):
            ax.annotate(f"{v:.2f}", (i + dx, v), (0, 8), textcoords="offset points", ha="center", fontsize=8, color="#333333")
    ax.axhline(t2["min_ratio"].iloc[0], color=ORANGE, lw=1.5, ls="--", label="T2 threshold")
    ax.axhline(1, color=GREY, lw=1)
    n = e[e["method"] == best].set_index("event_id")["n_buildings"]
    ax.set_xticks(range(len(events)), [f"{pd.Timestamp(d):%-d %b}\n{n.get(d, 0)} buildings" for d in events])
    ax.set_ylim(0, 1.15 * e.loc[e["method"].isin([best, "seasonal_naive"]), "ratio"].max())
    ax.set_xlabel("Event, by first date (2016)")
    ax.set_ylabel("Unusual / ordinary CRPS\n(median across buildings)")
    ax.set_title("Unusual-day error by event", pad=26)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1), ncols=3, borderaxespad=0.2)
    _save(fig, out, "ratio_by_event")


def plot_coverage(out: Path) -> None:
    s = pd.read_csv(out / "summary.csv")
    methods = list(s["method"].unique())
    fig, axes = plt.subplots(1, len(INTERVALS), figsize=(10, 3.8), sharey=True, layout="constrained")
    for ax, pct in zip(axes, INTERVALS):
        for kind, dy in (("ordinary", -0.12), ("unusual", 0.12)):
            t = s[s["days"] == kind].set_index("method").loc[methods]
            ax.plot(100 * t[f"cov{pct}"], np.arange(len(methods)) + dy, MARKER[kind], ms=7, color=COLOR[kind], label=f"{kind.capitalize()} days")
        ax.axvline(pct, color="#222222", lw=1.5, ls="--", label="Target")
        _method_axis(ax, methods)
        ax.set_xlim(0, 100)
        ax.set_xlabel("Hours inside (%)")
        ax.set_title(f"{pct}% interval")
    fig.suptitle("Coverage of raw, uncalibrated intervals (median across buildings)", x=0.01, ha="left")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncols=3)
    _save(fig, out, "coverage")


def plot_pit(out: Path) -> None:
    p = pd.read_csv(out / "pit.csv")
    methods = list(p["method"].unique())
    p["share"] = p["hours"] / p.groupby(["method", "days"])["hours"].transform("sum")
    fig, axes = plt.subplots(2, len(methods), figsize=(12, 4.6), sharex=True, sharey=True, layout="constrained")
    for i, kind in enumerate(("ordinary", "unusual")):
        for ax, m in zip(axes[i], methods):
            t = p[(p["method"] == m) & (p["days"] == kind)].sort_values("bin")
            n = len(t)
            ax.bar((t["bin"] + 0.5) / n, 100 * t["share"], width=0.8 / n, color=COLOR[kind])
            ax.axhline(100 / n, color="#222222", lw=1, ls="--")
            ax.grid(axis="x", visible=False)
            if i == 0:
                ax.set_title(_label(m).replace(", ", "\n"), fontsize=9)
        axes[i][0].set_ylabel(f"{kind.capitalize()} days\n% of hours")
    fig.supxlabel("Where the real load fell in the forecast range (PIT). Dashed = perfectly calibrated", fontsize=10)
    _save(fig, out, "pit")


def pick_example(scores: pd.DataFrame) -> tuple[str, pd.Timestamp, pd.Timestamp]:
    """Fixed rule, blind to the scores: the bank holiday with most buildings (earliest if tied), the
    same weekday two weeks before, and the building of median mean load among those with both days."""
    s = scores[scores["method"] == scores["method"].iloc[0]]
    counts = s[s["is_bank_holiday"]].groupby("date").size()
    for holiday in counts.sort_index().sort_values(ascending=False, kind="stable").index:
        ordinary = holiday - pd.Timedelta(days=14)
        both = s[s["date"].isin([holiday, ordinary])].groupby("building")["is_unusual"].agg(["size", "sum"])
        both = both.index[(both["size"] == 2) & (both["sum"] == 1)]
        if len(both):
            load = s[s["building"].isin(both)].groupby("building")["mean_load"].mean().sort_values(kind="stable")
            return load.index[(len(load) - 1) // 2], ordinary, holiday
    raise LookupError("no building has both a bank holiday and an ordinary day two weeks before it")


def plot_examples(out: Path) -> None:
    building, ordinary, holiday = pick_example(read_scores(out / "scores.csv"))
    t2 = pd.read_csv(out / "t2.csv")
    best = t2.loc[t2["best_chronos2"], "method"].iloc[0]
    truth = np.load(out / "forecasts" / "truth.npz")
    levels = truth["levels"]
    lo, mid, hi = (int(np.flatnonzero(np.isclose(levels, p))[0]) for p in (0.05, 0.5, 0.95))
    fig, axes = plt.subplots(2, 2, figsize=(10, 6), sharex=True, sharey=True, layout="constrained")
    for row, m in zip(axes, ("seasonal_naive", best)):
        q = np.load(out / "forecasts" / f"{m}.npz")["q"]
        for ax, date, kind in zip(row, (ordinary, holiday), ("ordinary", "bank holiday")):
            i = np.flatnonzero((truth["building"] == building) & (truth["date"] == np.datetime64(date, "D")))[0]
            ax.fill_between(range(24), q[i, :, lo], q[i, :, hi], color=BLUE, alpha=0.2, lw=0, label="90% interval")
            ax.plot(q[i, :, mid], color=BLUE, lw=2, label="Median forecast")
            ax.plot(truth["y"][i], color="#222222", lw=2, ls="--", label="Real load")
            ax.set_title(f"{_label(m)}: {date:%a %-d %b %Y} ({kind})", fontsize=10)
        row[0].set_ylabel("Load (kWh)")
    for ax in axes[1]:
        ax.set_xlabel("Hour of day")
        ax.set_xticks(range(0, 24, 6))
    axes[0][0].set_ylim(bottom=0)
    fig.suptitle(f"Example forecasts, {building}", x=0.01, ha="left")
    fig.legend(*axes[0][0].get_legend_handles_labels(), loc="outside lower center", ncols=3)
    _save(fig, out, "examples")


def make_plots(out: Path) -> None:
    (out / "plots").mkdir(exist_ok=True)
    with plt.rc_context(STYLE):
        for plot in (plot_crps, plot_ratios, plot_events, plot_coverage, plot_pit):
            plot(out)
        try:
            plot_examples(out)
        except LookupError as e:  # can happen in a --limit run
            print(f"examples plot skipped: {e}")
