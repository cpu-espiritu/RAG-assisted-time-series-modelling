"""Shared data loader: raw BDG-2 meters for one site -> one Dataset that every method uses.

Pipeline (build_from_frames):
    raw meters -> asserts (no negatives, no duplicate/skipped hours, no cumulative meters)
    -> check timestamps -> local wall-clock grid
    -> missing mask + flags (zero, flatline, clock change) + site-outage tag
    -> meter screen (>= 90% of hours present)
    -> truth (real readings, NaN where missing or flagged) + clean (gaps filled, model input only)
    -> day tags + splits -> windows (day-level rule) -> Dataset

The Dataset hands out four things: training_set(), inputs(split), calibration_set(), ground_truth(split).
The days a retrieval method may look up come from src/data/memory.py, which grows daily.

CLI:  python3 -m src.data.loader configs/data/bdg2_robin.yaml [--rebuild]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pickle
import warnings
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.data.calendar_features import load_calendar, tag_days
from src.data.splits import SPLITS, assign_split, load_splits
from src.data.windowing import INTERP, MISSING, REAL, SEASONAL, WindowSpec, make_windows

ROOT = Path(__file__).resolve().parents[2]
EVAL_SPLITS = ("validation", "calibration", "test")
SEASON_HOURS = 168  # long gaps are filled from the same hour one week earlier
FLAG_KINDS = ("zero", "flatline")  # faults; clock-change slots are tracked separately (not a fault)


# ---------------------------------------------------------------- handouts


@dataclass(frozen=True)
class TrainingSet:
    """Fixed training days for models with fitted weights (memory split only, never grows)."""

    index: pd.DataFrame
    X: np.ndarray
    Y: np.ndarray


@dataclass(frozen=True)
class Inputs:
    """What a method may see when forecasting: input windows and tags. No targets."""

    index: pd.DataFrame
    X: np.ndarray


@dataclass(frozen=True)
class CalibrationSet:
    """Calibration windows with real targets, for conformal scores."""

    index: pd.DataFrame
    X: np.ndarray
    Y_true: np.ndarray


@dataclass(frozen=True)
class GroundTruth:
    """Real target days for scoring (complete days only, never filled)."""

    index: pd.DataFrame
    Y_true: np.ndarray


@dataclass
class Dataset:
    site: str
    tz: str
    buildings: pd.DataFrame  # kept meters: metadata + share of hours present
    dropped: pd.DataFrame  # meters removed by the screen and why
    days: pd.DataFrame  # one row per local date: tags + outage_hours + split
    missing: pd.DataFrame  # hourly, True = no reading
    flags: dict[str, pd.DataFrame]  # hourly, per kind in FLAG_KINDS
    clock_change: pd.Series  # hourly, True = the slot that doesn't exist or repeats when clocks change
    site_outage: pd.Series  # hourly, True = more than the set share of site meters read 0
    truth: pd.DataFrame  # hourly, real readings, NaN where missing, flagged or clock change
    clean: pd.DataFrame  # hourly, gaps filled (model input only)
    fill_kind: pd.DataFrame  # hourly, REAL / INTERP / SEASONAL / MISSING
    windows: pd.DataFrame  # one row per window
    windows_dropped: pd.DataFrame  # windows not built, per split and reason
    X: np.ndarray
    Y: np.ndarray  # target day, complete: Y_true with the clock-change slot filled (training)
    Y_true: np.ndarray  # target day as scored: NaN only in the clock-change slot
    timestamp_check: dict = field(default_factory=dict)
    config: dict = field(default_factory=dict)

    def _select(self, split: str) -> tuple[pd.DataFrame, np.ndarray]:
        mask = (self.windows["split"] == split).to_numpy()
        return self.windows.loc[mask].copy(), mask

    def training_set(self) -> TrainingSet:
        index, m = self._select("memory")
        return TrainingSet(index, self.X[m].copy(), self.Y[m].copy())

    def inputs(self, split: str) -> Inputs:
        _check_eval_split(split)
        index, m = self._select(split)
        return Inputs(index, self.X[m].copy())

    def calibration_set(self) -> CalibrationSet:
        index, m = self._select("calibration")
        return CalibrationSet(index, self.X[m].copy(), self.Y_true[m].copy())

    def ground_truth(self, split: str) -> GroundTruth:
        _check_eval_split(split)
        index, m = self._select(split)
        return GroundTruth(index, self.Y_true[m].copy())

    def summary(self) -> str:
        w = self.windows
        tc = self.timestamp_check
        lines = [
            f"site {self.site} ({self.tz}), timestamps: {self.config.get('timestamps')}",
            f"timestamp check: {tc.get('verdict')} (best shift {tc.get('shift_hours')} h, corr {tc.get('corr', float('nan')):.3f})",
            f"hours: {self.truth.index[0]} to {self.truth.index[-1]} ({len(self.truth)})",
            f"meters kept: {len(self.buildings)} of {len(self.buildings) + len(self.dropped)}",
        ]
        for b, row in self.dropped.iterrows():
            lines.append(f"  dropped {b}: {row['reason']}")
        if "low_res" in self.buildings:
            lines.append(f"low-resolution meters: {int(self.buildings['low_res'].sum())}")
        shares = [f"missing {self.missing.to_numpy().mean():.2%}"]
        shares += [f"{k} {self.flags[k].to_numpy().mean():.2%}" for k in FLAG_KINDS]
        lines.append("hours (kept meters): " + ", ".join(shares))
        lines.append(f"clock-change slots (not scored): {int(self.clock_change.sum())}")
        lines.append(f"site outage hours: {int(self.site_outage.sum())}")
        lines.append("windows per split:")
        drops = self.windows_dropped.pivot_table(index="split", columns="reason", values="windows", aggfunc="sum")
        for s in SPLITS:
            ws = w[w["split"] == s]
            d = drops.loc[s].fillna(0).astype(int).to_dict() if s in drops.index else {}
            dropped = ", ".join(f"{n} {r}" for r, n in d.items()) or "none"
            lines.append(f"  {s:<11} {len(ws):6d} kept ({ws['date'].nunique()} days) | dropped: {dropped}")
        n_x = max(len(w) * self.X.shape[1], 1)
        lines.append(
            f"input hours filled: {w['n_interp_x'].sum() / n_x:.2%} interpolated, "
            f"{w['n_seasonal_x'].sum() / n_x:.2%} from a week earlier"
        )
        mem = w[w["split"] == "memory"]
        if len(mem):
            last = mem["issue_time"].max() + pd.Timedelta(hours=self.Y_true.shape[1])
            lines.append(f"training set: last target ends {last}")
        return "\n".join(lines)


def _check_eval_split(split: str) -> None:
    if split not in EVAL_SPLITS:
        raise ValueError(f"split must be one of {EVAL_SPLITS}; memory windows come from training_set()")


# ---------------------------------------------------------------- raw data


def load_bdg2_site(meters_path: str | Path, metadata_path: str | Path, site: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Raw hourly meters for one site (only that site's columns are read) and its building metadata."""
    header = pd.read_csv(meters_path, nrows=0).columns
    cols = [c for c in header if c.startswith(f"{site}_")]  # prefix, so Lamb_education_Robin is not Robin
    if not cols:
        raise ValueError(f"no meters for site {site!r} in {meters_path}")
    raw = pd.read_csv(meters_path, usecols=["timestamp", *cols], parse_dates=["timestamp"], index_col="timestamp")
    meta = pd.read_csv(metadata_path)
    meta = meta[meta["site_id"] == site].set_index("building_id")
    return raw.sort_index(), meta


def assert_raw_ok(raw: pd.DataFrame) -> None:
    """Hard checks on the raw file. Any failure stops the build: these should never happen in BDG-2."""
    neg = (raw < 0).sum()
    assert neg.sum() == 0, f"negative readings: {neg[neg > 0].to_dict()}"

    step = raw.index.to_series().diff().iloc[1:]
    bad = step.index[step != pd.Timedelta(hours=1)]
    assert raw.index.is_unique and len(bad) == 0, f"duplicate or skipped hours at: {list(bad[:5])}"

    # A cumulative meter (a counter) almost never goes down and goes up most hours.
    changes = raw.apply(lambda s: s.dropna().diff().iloc[1:])
    cum = raw.columns[((changes < 0).mean() < 0.01) & ((changes > 0).mean() > 0.5)]
    assert len(cum) == 0, f"cumulative meters (values only go up): {list(cum)}"


def site_timezone(meta: pd.DataFrame) -> str:
    zones = meta["timezone"].dropna().unique()
    if len(zones) != 1:
        raise ValueError(f"expected one timezone for the site, got {list(zones)}")
    return str(zones[0])


def check_timestamps(raw: pd.DataFrame, tz: str) -> dict:
    """Are the raw timestamps local wall-clock time or UTC?

    Buildings follow local clocks: the weekday morning ramp-up happens at the same local hour all
    year. If the timestamps are UTC, the summer profile (daylight saving) appears one hour earlier
    than the winter one. We find the shift that best lines the two profiles up:
    0 -> local, minus the DST offset -> UTC, anything else -> unclear.
    """
    dst_offset = (
        pd.Timestamp("2016-07-15").tz_localize(tz).utcoffset() - pd.Timestamp("2016-01-15").tz_localize(tz).utcoffset()
    ) / pd.Timedelta(hours=1)
    if dst_offset == 0:
        return {"verdict": "unclear", "shift_hours": None, "corr": float("nan"), "note": "no daylight saving"}

    scaled = raw / raw.median()  # each meter on a comparable scale
    load = scaled.mean(axis=1, skipna=True)
    load = load[load.index.dayofweek < 5]
    winter = load[load.index.month.isin([1, 2, 11, 12])].groupby(lambda t: t.hour).mean()
    summer = load[load.index.month.isin([5, 6, 7, 8])].groupby(lambda t: t.hour).mean()
    w, s = winter.reindex(range(24)).to_numpy(), summer.reindex(range(24)).to_numpy()

    corr = {k: float(np.corrcoef(s, np.roll(w, k))[0, 1]) for k in range(-3, 4)}
    best = max(corr, key=corr.get)
    verdict = "local" if best == 0 else "utc" if best == -int(dst_offset) else "unclear"
    return {"verdict": verdict, "shift_hours": best, "corr": corr[best]}


def clock_change_hours(grid: pd.DatetimeIndex, tz: str) -> np.ndarray:
    """The wall-clock slot that doesn't exist (spring) or happens twice (autumn) when clocks change.

    Not a fault: the slot just isn't one normal hour, so it is never scored and the other 23 hours
    of the day are."""
    return np.asarray(grid.tz_localize(tz, ambiguous="NaT", nonexistent="NaT").isna())


def to_local_grid(raw: pd.DataFrame, tz: str, timestamps: str) -> tuple[pd.DataFrame, np.ndarray]:
    """Put the meters on a local wall-clock grid with exactly 24 hourly slots per day.

    UTC data is converted to local time first. The autumn repeated hour (two readings for one
    slot) is averaged and the spring missing hour is left empty; both slots are marked as
    clock-change slots.
    """
    if timestamps == "utc":
        local = raw.index.tz_localize("UTC").tz_convert(tz).tz_localize(None)
    elif timestamps == "local":
        local = raw.index
    else:
        raise ValueError(f"timestamps must be 'local' or 'utc', got {timestamps!r}")
    values = raw.set_axis(local).groupby(level=0).mean()

    start = values.index.min().normalize()
    end = values.index.max().normalize() + pd.Timedelta(hours=23)
    grid = pd.date_range(start, end, freq="h", name="timestamp")
    return values.reindex(grid), clock_change_hours(grid, tz)


# ---------------------------------------------------------------- flags and screen


def flatline(s: pd.Series, min_hours: int) -> pd.Series:
    """Hours in a run of min_hours+ identical non-zero readings (a stuck meter).

    A run at the meter's lowest non-zero reading is kept: that is a real floor (e.g. a building
    sitting at baseload with a coarse meter), not a stuck value. The floor is taken over the whole
    period, so it is data-quality information, not load information.
    """
    run = s.ne(s.shift()).cumsum()
    long = (s.groupby(run).transform("size") >= min_hours) & s.notna() & (s != 0)
    floor = s[s > 0].min()
    return long & (s != floor)


def distinct_values(values: pd.DataFrame) -> pd.Series:
    """Number of distinct non-zero readings per meter. Few distinct values = a coarse
    (low-resolution) meter, whose readings repeat naturally for longer."""
    return values.where(values > 0).nunique().rename("distinct_values")


def flag_hours(values: pd.DataFrame, cleaning: dict) -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    """Missing mask plus one boolean table per fault kind ("flagged" = any fault).

    Low-resolution meters (fewer than low_res_max_distinct distinct non-zero readings) get the
    longer flatline_hours_low_res threshold. Returns (masks, resolution table per meter).
    """
    resolution = distinct_values(values).to_frame()
    resolution["low_res"] = resolution["distinct_values"] < cleaning["low_res_max_distinct"]
    flat = pd.DataFrame(
        {
            b: flatline(values[b], cleaning["flatline_hours_low_res"] if low else cleaning["flatline_hours"])
            for b, low in resolution["low_res"].items()
        },
        index=values.index,
    )
    out = {"missing": values.isna(), "zero": values == 0, "flatline": flat}
    out["flagged"] = out["zero"] | out["flatline"]
    return out, resolution


def site_outage(values: pd.DataFrame, zero_frac: float) -> pd.Series:
    """Hours when more than zero_frac of the site's meters (those with a reading) read exactly 0:
    whole-site data loss rather than one broken meter."""
    share = (values == 0).sum(axis=1) / values.notna().sum(axis=1).replace(0, np.nan)
    return (share > zero_frac).rename("site_outage")


def screen_meters(missing: pd.DataFrame, min_present_frac: float) -> tuple[list[str], pd.DataFrame]:
    """Keep meters with a reading in at least min_present_frac of hours (availability, not values)."""
    present = 1 - missing.mean()
    keep = present.index[present >= min_present_frac].tolist()
    dropped = present[present < min_present_frac].rename("present").to_frame()
    dropped["reason"] = [f"{p:.1%} of hours present (need {min_present_frac:.0%})" for p in dropped["present"]]
    return keep, dropped


def fill_gaps(truth: pd.DataFrame, max_interp_hours: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Model-input series: short gaps interpolated, long gaps copied from the same hour a week earlier.

    Week-earlier fill only looks backwards. Linear interpolation uses the value just after a gap;
    windowing.no_lookahead stops that value from leaking across an issue time.
    Returns (clean, kind) where kind is REAL / INTERP / SEASONAL / MISSING per hour.
    """
    clean = truth.copy()
    kind = pd.DataFrame(REAL, index=truth.index, columns=truth.columns, dtype="int8")
    for b in truth.columns:
        s = truth[b].copy()
        k = pd.Series(REAL, index=s.index, dtype="int8")
        gap = s.isna()
        gap_len = gap.groupby(gap.ne(gap.shift()).cumsum()).transform("size").where(gap, 0)
        interp = s.interpolate(method="linear", limit_area="inside")
        short = gap & (gap_len <= max_interp_hours) & interp.notna()
        s[short] = interp[short]
        k[short] = INTERP
        while True:  # chain week-earlier copies until nothing more can be filled
            prev = s.shift(SEASON_HOURS)
            fillable = s.isna() & prev.notna()
            if not fillable.any():
                break
            s[fillable] = prev[fillable]
            k[fillable] = SEASONAL
        k[s.isna()] = MISSING
        clean[b], kind[b] = s, k
    return clean, kind


# ---------------------------------------------------------------- build


def build_from_frames(raw: pd.DataFrame, meta: pd.DataFrame, cfg: dict, splits: dict, calendar: dict) -> Dataset:
    """The whole pipeline on in-memory frames (used by build_dataset and by the tests)."""
    assert_raw_ok(raw)
    tz = site_timezone(meta)
    check = check_timestamps(raw, tz)
    if check["verdict"] in ("local", "utc") and check["verdict"] != cfg["timestamps"]:
        msg = (
            f"config says timestamps are {cfg['timestamps']!r} but the load profiles look {check['verdict']!r} "
            f"(summer/winter shift {check['shift_hours']} h). Fix `timestamps` in the data config."
        )
        if cfg.get("strict_timestamp_check", True):
            raise ValueError(msg)
        warnings.warn(msg)

    c = cfg["cleaning"]
    values, clock_change = to_local_grid(raw, tz, cfg["timestamps"])
    outage = site_outage(values, c["site_outage_zero_frac"])  # all site meters, before the screen
    fl, resolution = flag_hours(values, c)
    keep, dropped = screen_meters(fl["missing"], c["min_present_frac"])
    if not keep:
        raise ValueError("every meter was dropped; loosen cleaning.min_present_frac")

    truth = values[keep].mask(fl["missing"][keep] | fl["flagged"][keep])
    truth.loc[clock_change] = np.nan  # not one normal hour: never scored, filled for input
    clean, kind = fill_gaps(truth, c["max_interp_hours"])

    dates = pd.date_range(truth.index[0], truth.index[-1].normalize(), freq="D")
    days = tag_days(dates, calendar, tz)
    days["outage_hours"] = outage.groupby(outage.index.normalize()).sum().reindex(dates, fill_value=0).astype(int)
    days["split"] = assign_split(days.index, splits)

    spec = WindowSpec(**cfg["window"])
    windows, X, Y, Y_true, windows_dropped = make_windows(clean, truth, kind, days, spec, clock_change)

    buildings = meta.reindex(keep)
    buildings["present"] = 1 - fl["missing"][keep].mean()
    buildings = buildings.join(resolution)
    return Dataset(
        site=cfg["site"],
        tz=tz,
        buildings=buildings,
        dropped=dropped,
        days=days,
        missing=fl["missing"][keep],
        flags={k: fl[k][keep] for k in FLAG_KINDS},
        clock_change=pd.Series(clock_change, index=values.index, name="clock_change"),
        site_outage=outage,
        truth=truth,
        clean=clean,
        fill_kind=kind,
        windows=windows,
        windows_dropped=windows_dropped,
        X=X,
        Y=Y,
        Y_true=Y_true,
        timestamp_check=check,
        config=cfg,
    )


def _cache_key(cfg: dict, files: list[Path]) -> str:
    """Changes when the config, split/calendar files, raw files or loader code change."""
    h = hashlib.sha256(json.dumps(cfg, sort_keys=True, default=str).encode())
    for p in files:
        st = p.stat()
        h.update(f"{p.name}:{st.st_size}:{st.st_mtime_ns}".encode())
    for code in sorted(Path(__file__).parent.glob("*.py")):
        h.update(code.read_bytes())
    return h.hexdigest()[:12]


def build_dataset(config_path: str | Path, use_cache: bool = True) -> Dataset:
    """Load the data config, build the Dataset (or read it from the cache) and return it."""
    cfg = yaml.safe_load(Path(config_path).read_text())
    paths = {k: ROOT / v for k, v in cfg["paths"].items()}
    splits_file, calendar_file = ROOT / cfg["splits"], ROOT / cfg["calendar"]

    key = _cache_key(cfg, [splits_file, calendar_file, paths["meters"], paths["metadata"]])
    cache = paths["cache_dir"] / f"{cfg['site'].lower()}_{key}.pkl"
    if use_cache and cache.exists():
        with cache.open("rb") as f:
            return pickle.load(f)

    raw, meta = load_bdg2_site(paths["meters"], paths["metadata"], cfg["site"])
    ds = build_from_frames(raw, meta, cfg, load_splits(splits_file), load_calendar(calendar_file))

    cache.parent.mkdir(parents=True, exist_ok=True)
    with cache.open("wb") as f:
        pickle.dump(ds, f)
    return ds


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Build the shared dataset and print a summary.")
    ap.add_argument("config", help="data config, e.g. configs/data/bdg2_robin.yaml")
    ap.add_argument("--rebuild", action="store_true", help="ignore the cache")
    args = ap.parse_args(argv)
    # Run as a script this file is `__main__`, and a cache pickled from here could only be opened by
    # another `__main__`. Going through the imported module makes the cache readable from anywhere.
    from src.data import loader

    print(loader.build_dataset(args.config, use_cache=not args.rebuild).summary())


if __name__ == "__main__":
    main()
