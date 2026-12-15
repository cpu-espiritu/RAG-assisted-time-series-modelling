"""Leakage and unit tests for the shared data loader, on a small synthetic site (no data/ needed).

The fake site has UTC timestamps, a daily profile that follows London clocks, and three meters:
  A: clean
  B: a 2 h gap, a 30 h gap, a 30 h stuck run, a negative reading, and a gap just before a midnight
  C: 20% of hours missing (should be dropped)
"""

from dataclasses import fields

import numpy as np
import pandas as pd
import pytest

from src.data.calendar_features import load_calendar
from src.data.loader import ROOT, Inputs, build_from_frames
from src.data.splits import load_splits, parse_splits
from src.data.windowing import INTERP, SEASONAL

TZ = "Europe/London"
A, B, C = "Robin_education_A", "Robin_office_B", "Robin_lodging_C"
SPLITS = load_splits(ROOT / "configs/splits.yaml")
CALENDAR = load_calendar(ROOT / "configs/calendars/robin.yaml")
CFG = {
    "site": "Robin",
    "timestamps": "utc",
    "strict_timestamp_check": True,
    "cleaning": {"max_missing_frac": 0.10, "max_interp_hours": 3, "stuck_run_hours": 24},
    "window": {"input_hours": 168, "output_hours": 24, "issue_hour": 0, "max_filled_input_hours": 24},
}
MIDNIGHT_GAP = ("2017-05-09 22:00", "2017-05-09 23:00")  # right before the 2017-05-10 issue time
STUCK = ("2016-08-10 00:00", "2016-08-11 05:00")


def local_between(local: pd.DatetimeIndex, start: str, end: str) -> np.ndarray:
    return np.asarray((local >= pd.Timestamp(start)) & (local <= pd.Timestamp(end)))


def make_raw() -> tuple[pd.DataFrame, pd.DataFrame]:
    utc = pd.date_range("2016-01-01 00:00", "2017-12-31 23:00", freq="h")
    local = utc.tz_localize("UTC").tz_convert(TZ).tz_localize(None)
    rng = np.random.default_rng(0)
    busy = (local.hour >= 8) & (local.hour < 18) & (local.dayofweek < 5)

    def meter(base: float) -> np.ndarray:
        return base * (1 + 1.0 * busy) + rng.normal(0, 0.05 * base, len(utc))

    raw = pd.DataFrame({A: meter(100), B: meter(50), C: meter(80)}, index=utc)
    raw.index.name = "timestamp"
    b = raw[B].to_numpy().copy()
    b[local_between(local, "2016-06-15 10:00", "2016-06-15 11:00")] = np.nan  # short gap
    b[local_between(local, "2016-07-01 00:00", "2016-07-02 05:00")] = np.nan  # long gap
    b[local_between(local, *STUCK)] = 42.0  # stuck meter
    b[local_between(local, "2016-09-01 12:00", "2016-09-01 12:00")] = -5.0  # negative reading
    b[local_between(local, *MIDNIGHT_GAP)] = np.nan  # gap up to an issue time
    raw[B] = b
    c = raw[C].to_numpy().copy()
    c[rng.random(len(c)) < 0.2] = np.nan
    raw[C] = c

    meta = pd.DataFrame(
        {"site_id": "Robin", "timezone": TZ, "primaryspaceusage": ["Education", "Office", "Lodging"]},
        index=pd.Index([A, B, C], name="building_id"),
    )
    return raw, meta


def build(raw, meta, **overrides):
    return build_from_frames(raw, meta, {**CFG, **overrides}, SPLITS, CALENDAR)


@pytest.fixture(scope="module")
def frames():
    return make_raw()


@pytest.fixture(scope="module")
def ds(frames):
    return build(*frames)


def window(ds, building: str, date: str) -> int:
    w = ds.windows
    hit = w.index[(w["building"] == building) & (w["date"] == pd.Timestamp(date))]
    assert len(hit) == 1, f"no single window for {building} on {date}"
    return ds.windows.index.get_loc(hit[0])


# ---------------------------------------------------------------- time


def test_timestamp_check_detects_utc(ds, frames):
    assert ds.timestamp_check["verdict"] == "utc"
    with pytest.raises(ValueError, match="timestamps"):
        build(*frames, timestamps="local")


def test_grid_has_24_slots_every_local_day(ds):
    assert len(ds.truth) == 24 * len(ds.days)
    assert ds.truth.index[0] == pd.Timestamp("2016-01-01 00:00")
    assert (ds.truth.index.to_series().groupby(ds.truth.index.normalize()).size() == 24).all()


def test_clock_change_hours_are_not_scored(ds):
    for day in ["2016-03-27", "2016-10-30", "2017-03-26", "2017-10-29"]:
        assert ds.days.loc[day, "is_dst_change"]
        assert ds.truth.loc[f"{day} 01:00":f"{day} 02:00", A].isna().all()
        assert ds.clean.loc[f"{day} 01:00":f"{day} 02:00", A].notna().all()


# ---------------------------------------------------------------- cleaning


def test_gappy_meter_dropped(ds):
    assert C in ds.dropped.index and C not in ds.truth.columns
    assert list(ds.truth.columns) == [A, B]


def test_stuck_and_negative_hours_masked(ds):
    assert ds.truth.loc[STUCK[0] : STUCK[1], B].isna().all()
    assert np.isnan(ds.truth.loc["2016-09-01 12:00", B])


def test_short_gaps_interpolated_long_gaps_from_last_week(ds):
    assert (ds.fill_kind.loc["2016-06-15 10:00":"2016-06-15 11:00", B] == INTERP).all()
    assert (ds.fill_kind.loc["2016-07-01 00:00":"2016-07-02 05:00", B] == SEASONAL).all()
    week_before = ds.clean.loc["2016-06-24 00:00":"2016-06-25 05:00", B].to_numpy()
    np.testing.assert_array_equal(ds.clean.loc["2016-07-01 00:00":"2016-07-02 05:00", B].to_numpy(), week_before)


def test_truth_is_raw_never_filled(ds, frames):
    raw, _ = frames
    grid = ds.truth.index
    utc = grid.tz_localize(TZ, ambiguous="NaT", nonexistent="NaT").tz_convert("UTC").tz_localize(None)
    ok = ~utc.isna()
    for b in [A, B]:
        truth = ds.truth[b].to_numpy()[ok]
        rawv = raw[b].reindex(utc[ok]).to_numpy()
        valid = ~np.isnan(truth)
        np.testing.assert_array_equal(truth[valid], rawv[valid])
        assert np.isnan(truth[np.isnan(rawv)]).all()  # a raw gap is never filled in truth


# ---------------------------------------------------------------- windows


def test_window_shapes_and_issue_time(ds):
    assert ds.X.shape[1] == 168 and ds.Y.shape[1] == 24 and ds.Y_true.shape[1] == 24
    assert (ds.windows["issue_time"] == ds.windows["date"]).all()  # issued at local midnight


def test_input_is_the_week_before_issue(ds):
    for i in range(0, len(ds.windows), 97):
        row = ds.windows.iloc[i]
        t = row["issue_time"]
        expected = ds.clean.loc[t - pd.Timedelta(hours=168) : t - pd.Timedelta(hours=1), row["building"]]
        if ds.fill_kind.loc[t - pd.Timedelta(hours=1), row["building"]] != INTERP:
            np.testing.assert_array_equal(ds.X[i], expected.to_numpy())
        np.testing.assert_array_equal(
            ds.Y_true[i], ds.truth.loc[t : t + pd.Timedelta(hours=23), row["building"]].to_numpy()
        )


@pytest.mark.parametrize("issue", ["2017-05-10", "2016-11-01", "2017-01-01", "2017-04-01", "2017-10-30"])
def test_no_lookahead_changing_the_future_leaves_inputs_unchanged(ds, frames, issue):
    raw, meta = frames
    local = raw.index.tz_localize("UTC").tz_convert(TZ).tz_localize(None)
    future = raw.copy()
    future.loc[np.asarray(local >= pd.Timestamp(issue))] *= 1.37  # every value at or after the issue time
    changed = build(future, meta)
    for b in [A, B]:
        np.testing.assert_array_equal(ds.X[window(ds, b, issue)], changed.X[window(changed, b, issue)])


def test_gap_before_midnight_is_forward_filled_not_interpolated(ds):
    x = ds.X[window(ds, B, "2017-05-10")]
    assert x[-1] == x[-2] == x[-3]


# ---------------------------------------------------------------- splits and handouts


def test_splits_follow_config(ds):
    w = ds.windows
    for name, (start, end) in SPLITS.items():
        dates = w.loc[w["split"] == name, "date"]
        assert len(dates) and dates.min() >= start and dates.max() <= end
    split_of = w.drop_duplicates("date").set_index("date")["split"]
    assert split_of[pd.Timestamp("2016-10-31")] == "memory"
    assert split_of[pd.Timestamp("2016-11-01")] == "validation"
    assert split_of[pd.Timestamp("2017-03-31")] == "calibration"
    assert split_of[pd.Timestamp("2017-04-01")] == "test"
    assert not w.duplicated(["building", "date"]).any()


def test_overlapping_splits_rejected():
    bad = {name: {"start": s.date(), "end": e.date()} for name, (s, e) in SPLITS.items()}
    bad["validation"]["start"] = pd.Timestamp("2016-10-15").date()
    with pytest.raises(ValueError):
        parse_splits(bad)


def test_memory_bank_futures_end_before_validation(ds):
    mb = ds.memory_bank()
    assert (mb.index["split"] == "memory").all()
    assert (mb.index["issue_time"] + pd.Timedelta(hours=24)).max() <= SPLITS["validation"][0]
    assert not np.isnan(mb.Y).any() and not np.isnan(mb.X).any()


def test_inputs_carry_no_targets(ds):
    assert {f.name for f in fields(Inputs)} == {"index", "X"}
    with pytest.raises(ValueError):
        ds.inputs("memory")
    cal, gt = ds.calibration_set(), ds.ground_truth("calibration")
    np.testing.assert_array_equal(cal.Y_true, gt.Y_true)
    assert (ds.inputs("calibration").index.index == gt.index.index).all()


def test_day_tags(ds):
    d = ds.days
    assert d.loc["2016-12-26", "day_type"] == "holiday" and d.loc["2016-12-26", "is_bank_holiday"]
    assert d.loc["2016-11-12", "day_type"] == "weekend"
    assert d.loc["2016-11-15", "term"] == "term1" and d.loc["2016-08-15", "term"] == "vacation"
    assert {"dow", "day_type", "term", "is_dst_change"} <= set(ds.windows.columns)


def test_same_config_same_data(ds, frames):
    again = build(*frames)
    for a, b in [(ds.X, again.X), (ds.Y, again.Y), (ds.Y_true, again.Y_true)]:
        np.testing.assert_array_equal(a, b)
    pd.testing.assert_frame_equal(ds.windows, again.windows)
