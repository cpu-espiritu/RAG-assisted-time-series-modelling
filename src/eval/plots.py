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

BLUE, ORANGE, GREEN, GREY = "#257de0", "#f47230", "#0b8f6f", "#666666"
COLOR = {"ordinary": BLUE, "unusual": ORANGE}
MARKER = {"ordinary": "o", "unusual": "D"}  # shape as well as colour, for greyscale printing
LABEL = {
    "seasonal_naive": "Seasonal naive",
    "chronos2_168": "Chronos-2, 168 h",
    "chronos2_168_cal": "Chronos-2, 168 h + calendar",
    "chronos2_672": "Chronos-2, 672 h",
    "chronos2_672_cal": "Chronos-2, 672 h + calendar",
}
GROUPS = {  # every day is in exactly one of these
    "first_day_off": "First day off",
    "middle_days": "Middle days",
    "first_day_back": "First day back",
    "near_event": "Ordinary, near an event",
    "ordinary_workday": "Other workdays",
    "ordinary_weekend": "Other weekends",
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


def _focus(out: Path) -> list[tuple[str, float, str, str]]:
    """The follow-up plots compare T2's best Chronos-2 with the same history plus calendar:
    (method, offset, colour, marker)."""
    t2 = pd.read_csv(out / "t2.csv")
    best = t2.loc[t2["best_chronos2"], "method"].iloc[0]
    pair = [best.removesuffix("_cal"), best.removesuffix("_cal") + "_cal"]
    style = [(-0.14, BLUE, "o"), (0.14, GREEN, "s")]
    return [(m, *s) for m, s in zip(pair, style) if m in set(t2["method"])]


def plot_worst_days(out: Path) -> None:
    w = pd.read_csv(out / "worst_mix.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True, layout="constrained")
    for m, dy, color, marker in _focus(out):
        t = w[w["method"] == m].set_index("group").loc[list(GROUPS)]
        ys = np.arange(len(GROUPS)) + dy
        share = t["n_worst"].sum() / t["n_days"].sum()
        axes[0].barh(ys, t["n_worst"], height=0.26, color=color, label=_label(m))
        axes[1].plot(100 * t["share_in_worst"], ys, marker, ms=8, color=color, label=_label(m))
        for ax, values, text in ((axes[0], t["n_worst"], "{:.0f}"), (axes[1], 100 * t["share_in_worst"], "{:.0f}%")):
            for v, y in zip(values, ys):
                if np.isfinite(v):
                    ax.annotate(text.format(v), (v, y), (7, 0), textcoords="offset points", va="center", fontsize=8, color="#333333",
                                bbox={"fc": "white", "ec": "none", "pad": 0.8}, zorder=3)
    axes[1].axvline(100 * share, color="#222222", lw=1.5, ls="--", label="Chance")
    axes[0].set_yticks(range(len(GROUPS)), list(GROUPS.values()))
    axes[0].set_ylim(len(GROUPS) - 0.5, -0.5)
    for ax, title, label in zip(
        axes, ("How many of the worst days", "How likely each kind of day is to be one"), ("Building-days", "Share of these days in a building's worst 10% (%)")
    ):
        ax.grid(axis="y", visible=False)
        ax.set_xlim(0, 1.12 * ax.get_xlim()[1])
        ax.set_title(title)
        ax.set_xlabel(label)
    fig.legend(*axes[1].get_legend_handles_labels(), loc="outside lower center", ncols=3)
    _save(fig, out, "worst_days")


def plot_range_vs_error(out: Path) -> None:
    f = pd.read_csv(out / "range_fifths.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), layout="constrained")
    for m, _, color, marker in _focus(out):
        t = f[f["method"] == m]
        axes[0].plot(t["bin"], t["rel_mae"], marker=marker, ms=7, lw=2, color=color, label=_label(m))
        axes[1].plot(t["bin"], 100 * t["coverage"], marker=marker, ms=7, lw=2, color=color, label=_label(m))
    axes[0].axhline(1, color=GREY, lw=1)
    axes[1].axhline(80, color="#222222", lw=1.5, ls="--", label="Target (80%)")
    axes[0].set_ylim(bottom=0)
    axes[1].set_ylim(50, 100)
    n = f["bin"].max() + 1
    for ax, title, label in zip(axes, ("Error", "Coverage"), ("MAE / building's average MAE", "Hours inside the 80% range (%)")):
        ax.set_xticks(range(n), ["Narrowest", *[""] * (n - 2), "Widest"])
        ax.set_xlabel("Days grouped by range width, equal groups")
        ax.set_ylabel(label)
        ax.set_title(title)
    fig.suptitle("Does a wider range mean a bigger error? (median across buildings)", x=0.01, ha="left")
    fig.legend(*axes[1].get_legend_handles_labels(), loc="outside lower center", ncols=3)
    _save(fig, out, "range_vs_error")


def plot_position(out: Path) -> None:
    p, d = pd.read_csv(out / "position.csv"), pd.read_csv(out / "position_dates.csv", parse_dates=["date"])
    names = [g for g in GROUPS if g in set(p["position"])]
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.4), sharey=True, layout="constrained", width_ratios=[1, 2.6])
    dates = d.drop_duplicates("date").sort_values("date").reset_index(drop=True)
    x = np.arange(len(dates)) + (dates["event_id"] != dates["event_id"].shift()).cumsum() - 1  # a gap between events
    for m, dx, color, marker in _focus(out):
        t = p[(p["method"] == m) & (p["event_id"] == "all")].set_index("position").reindex(names)
        xs = np.arange(len(names)) + dx
        axes[0].errorbar(xs, t["ratio"], yerr=[t["ratio"] - t["lo"], t["hi"] - t["ratio"]], fmt=marker, ms=7, lw=2, color=color, label=_label(m))
        r = d[d["method"] == m].set_index("date")["ratio"].reindex(dates["date"])
        for _, i in dates.groupby("event_id").groups.items():
            axes[1].plot(x[i], r.iloc[i], marker=marker, ms=6, lw=1.5, color=color)
    all_events = p[p["event_id"] == "all"].drop_duplicates("position").set_index("position")
    axes[0].set_xticks(range(len(names)), [f"{GROUPS[n]}\n{all_events.loc[n, 'n_events']} events" for n in names])
    axes[0].set_xlim(-0.5, len(names) - 0.5)
    short = {"first_day_off": "off", "middle_days": "", "first_day_back": "back"}
    axes[1].set_xticks(x, [f"{t:%-d}\n{t:%b}\n{short[k]}" for t, k in zip(dates["date"], dates["position"])], fontsize=8)
    for ax, title in zip(axes, ("By position, all events", "By date (off = first day off, back = first day back)")):
        ax.axhline(1, color=GREY, lw=1)
        ax.grid(axis="x", visible=False)
        ax.set_title(title)
    axes[0].set_ylim(bottom=0)
    axes[0].set_ylabel("CRPS / ordinary-day CRPS\n(median across buildings)")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncols=2)
    _save(fig, out, "position")


def plot_percentage(out: Path) -> None:
    t = pd.read_csv(out / "percentage_error.csv")
    fig, ax = plt.subplots(figsize=(8, 3.8), layout="constrained")
    for kind, dy in (("ordinary", -0.14), ("unusual", 0.14)):
        v = 100 * t[[f"pct_{kind}", f"pct_{kind}_lo", f"pct_{kind}_hi"]].to_numpy()
        ax.errorbar(v[:, 0], np.arange(len(t)) + dy, xerr=[v[:, 0] - v[:, 1], v[:, 2] - v[:, 0]], fmt=MARKER[kind], ms=7, lw=2, color=COLOR[kind], label=f"{kind.capitalize()} days")
        for i, x in enumerate(v[:, 0]):
            ax.annotate(f"{x:.1f}%", (x, i + dy), (0, 7 if dy < 0 else -14), textcoords="offset points", ha="center", fontsize=8, color="#333333")
    _method_axis(ax, list(t["method"]))
    ax.set_ylim(len(t) - 0.35, -0.5)  # room for the last label
    ax.set_xlim(left=0)
    ax.set_xlabel("Total error / total load (%), median across buildings with 95% CI")
    ax.set_title("Percentage error on ordinary and unusual days", pad=26)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1), ncols=2, borderaxespad=0.2)
    _save(fig, out, "percentage_error")


def make_plots(out: Path) -> None:
    (out / "plots").mkdir(exist_ok=True)
    with plt.rc_context(STYLE):
        for plot in (
            plot_crps, plot_ratios, plot_events, plot_coverage, plot_pit,
            plot_worst_days, plot_range_vs_error, plot_position, plot_percentage,
        ):
            plot(out)
        try:
            plot_examples(out)
        except LookupError as e:  # can happen in a --limit run
            print(f"examples plot skipped: {e}")
