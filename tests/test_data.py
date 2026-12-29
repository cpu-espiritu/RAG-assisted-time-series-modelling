"""Leakage and unit tests for the shared data loader, on a small synthetic site (no data/ needed).

The fake site has UTC timestamps, a daily profile that follows London clocks, and three meters:
  A: clean except one zero hour; A and B both read 0 for one hour (a site outage)
  B: a 2 h gap, a 30 h gap, a 30 h flatline above its minimum, a 30 h flatline at its minimum,
     and a gap just before a midnight issue time
  C: 20% of hours missing (dropped by the meter screen)
  D: a coarse low-resolution meter (whole numbers), with an 80 h stuck run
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
A, B, C, D = "Robin_education_A", "Robin_office_B", "Robin_lodging_C", "Robin_parking_D"
SPLITS = load_splits(ROOT / "configs/splits.yaml")
CALENDAR = load_calendar(ROOT / "configs/calendars/robin.yaml")
CFG = {
    "site": "Robin",
    "timestamps": "utc",
    "strict_timestamp_check": True,
    "cleaning": {
        "min_present_frac": 0.90, "flatline_hours": 24, "site_outage_zero_frac": 0.35, "max_interp_hours": 3,
        "low_res_max_distinct": 20, "flatline_hours_low_res": 72,
    },
    "window": {"input_hours": 168, "output_hours": 24, "issue_hour": 0, "max_filled_input_hours": 24},
}
SHORT_GAP = ("2016-06-15 10:00", "2016-06-15 11:00")
LONG_GAP = ("2016-07-01 00:00", "2016-07-02 05:00")
FLATLINE = ("2016-08-10 00:00", "2016-08-11 05:00")  # stuck at 42, above B's minimum
FLOOR_RUN = ("2016-09-05 00:00", "2016-09-06 05:00")  # at B's minimum (10): a real floor, kept
ZERO_HOUR = "2016-05-04 12:00"  # A only
OUTAGE_HOUR = "2017-06-01 03:00"  # A and B
MIDNIGHT_GAP = ("2017-05-09 22:00", "2017-05-09 23:00")  # right before the 2017-05-10 issue time
COARSE_STUCK = ("2016-08-20 00:00", "2016-08-23 07:00")  # 80 h on D, longer than the low-res threshold
DST_DAYS = ["2016-03-27", "2016-10-30", "2017-03-26", "2017-10-29"]


def local_between(local: pd.DatetimeIndex, start: str, end: str) -> np.ndarray:
    return np.asarray((local >= pd.Timestamp(start)) & (local <= pd.Timestamp(end)))


def make_raw() -> tuple[pd.DataFrame, pd.DataFrame]:
    utc = pd.date_range("2016-01-01 00:00", "2017-12-31 23:00", freq="h")
    local = utc.tz_localize("UTC").tz_convert(TZ).tz_localize(None)
    rng = np.random.default_rng(0)
    busy = (local.hour >= 8) & (local.hour < 18) & (local.dayofweek < 5)

    def meter(base: float) -> np.ndarray:
        return base * (1 + 1.0 * busy) + rng.normal(0, 0.05 * base, len(utc))

    raw = pd.DataFrame({A: meter(100), B: meter(50), C: meter(80), D: np.round(meter(4))}, index=utc)
    raw.index.name = "timestamp"
    a, b, c = (raw[m].to_numpy().copy() for m in (A, B, C))
    a[local_between(local, ZERO_HOUR, ZERO_HOUR)] = 0.0
    b[local_between(local, *SHORT_GAP)] = np.nan
    b[local_between(local, *LONG_GAP)] = np.nan
    b[local_between(local, *FLATLINE)] = 42.0
    b[local_between(local, *FLOOR_RUN)] = 10.0
    b[local_between(local, *MIDNIGHT_GAP)] = np.nan
    a[local_between(local, OUTAGE_HOUR, OUTAGE_HOUR)] = 0.0
    b[local_between(local, OUTAGE_HOUR, OUTAGE_HOUR)] = 0.0
    c[rng.random(len(c)) < 0.2] = np.nan
    d = raw[D].to_numpy().copy()
    d[local_between(local, *COARSE_STUCK)] = 6.0
    raw[A], raw[B], raw[C], raw[D] = a, b, c, d

    meta = pd.DataFrame(
        {"site_id": "Robin", "timezone": TZ, "primaryspaceusage": ["Education", "Office", "Lodging", "Parking"]},
        index=pd.Index([A, B, C, D], name="building_id"),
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


def has_window(ds, building: str, date: str) -> bool:
    w = ds.windows
    return bool(((w["building"] == building) & (w["date"] == pd.Timestamp(date))).any())


def window(ds, building: str, date: str) -> int:
    w = ds.windows
    hit = w.index[(w["building"] == building) & (w["date"] == pd.Timestamp(date))]
    assert len(hit) == 1, f"no single window for {building} on {date}"
    return ds.windows.index.get_loc(hit[0])


# ---------------------------------------------------------------- asserts on the raw file


def test_negative_reading_stops_the_build(frames):
    raw, meta = frames
    bad = raw.copy()
    bad.iloc[100, 0] = -1.0
    with pytest.raises(AssertionError, match="negative"):
        build(bad, meta)


def test_duplicate_hour_stops_the_build(frames):
    raw, meta = frames
    with pytest.raises(AssertionError, match="duplicate or skipped"):
        build(pd.concat([raw, raw.iloc[[500]]]).sort_index(), meta)


def test_skipped_hour_stops_the_build(frames):
    raw, meta = frames
    with pytest.raises(AssertionError, match="duplicate or skipped"):
        build(raw.drop(raw.index[500]), meta)


def test_cumulative_meter_stops_the_build(frames):
    raw, meta = frames
    bad = raw.copy()
    bad[A] = raw[A].cumsum()
    with pytest.raises(AssertionError, match="cumulative"):
        build(bad, meta)


# ---------------------------------------------------------------- time


def test_timestamp_check_detects_utc(ds, frames):
    assert ds.timestamp_check["verdict"] == "utc"
    with pytest.raises(ValueError, match="timestamps"):
        build(*frames, timestamps="local")


def test_grid_has_24_slots_every_local_day(ds):
    assert len(ds.truth) == 24 * len(ds.days)
    assert ds.truth.index[0] == pd.Timestamp("2016-01-01 00:00")
    assert (ds.truth.index.to_series().groupby(ds.truth.index.normalize()).size() == 24).all()


def test_clock_change_slot_is_unscored_not_a_fault(ds):
    assert ds.clock_change.sum() == len(DST_DAYS)
    for day in DST_DAYS:
        assert ds.days.loc[day, "is_dst_change"]
        assert ds.clock_change.loc[f"{day} 01:00"] and not ds.clock_change.loc[f"{day} 02:00"]
        assert np.isnan(ds.truth.loc[f"{day} 01:00", A]) and not np.isnan(ds.truth.loc[f"{day} 02:00", A])
        assert not np.isnan(ds.clean.loc[f"{day} 01:00", A])


@pytest.mark.parametrize("day", DST_DAYS)
def test_clock_change_day_keeps_its_23_real_hours(ds, day):
    i = window(ds, A, day)
    assert ds.windows.iloc[i]["n_unscored_y"] == 1
    assert np.isnan(ds.Y_true[i]).sum() == 1 and np.isnan(ds.Y_true[i][1])  # the 01:00 slot
    assert not np.isnan(ds.Y[i]).any()  # the training version is complete


# ---------------------------------------------------------------- screen, mask and flags


def test_meter_screen_drops_gappy_meter(ds):
    assert C in ds.dropped.index and C not in ds.truth.columns
    assert list(ds.truth.columns) == [A, B, D]
    assert (ds.buildings["present"] >= 0.90).all()


def test_low_resolution_meter_uses_longer_flatline_threshold(ds):
    assert ds.buildings.loc[D, "low_res"] and not ds.buildings.loc[[A, B], "low_res"].any()
    assert ds.flags["flatline"].loc[COARSE_STUCK[0] : COARSE_STUCK[1], D].all()
    # its natural weekend repeats (up to ~62 h) would trip the 24 h threshold but not the 72 h one
    assert ds.flags["flatline"][D].sum() == 80


def test_missing_mask(ds):
    assert ds.missing.loc[SHORT_GAP[0] : SHORT_GAP[1], B].all()
    assert not ds.missing.loc[ZERO_HOUR, A]  # a zero is a reading, not a blank


def test_zero_flag(ds):
    assert ds.flags["zero"].loc[ZERO_HOUR, A]
    assert np.isnan(ds.truth.loc[ZERO_HOUR, A])
    assert ds.flags["zero"][A].sum() == 2  # the zero hour and the outage hour


def test_flatline_flag_but_not_at_the_floor(ds):
    assert ds.flags["flatline"].loc[FLATLINE[0] : FLATLINE[1], B].all()
    assert not ds.flags["flatline"].loc[FLOOR_RUN[0] : FLOOR_RUN[1], B].any()
    assert ds.truth.loc[FLOOR_RUN[0] : FLOOR_RUN[1], B].eq(10.0).all()


def test_site_outage_tag(ds):
    assert ds.site_outage.loc[OUTAGE_HOUR]
    assert ds.site_outage.sum() == 1  # A's lone zero hour is one broken meter, not an outage
    assert ds.days.loc[OUTAGE_HOUR[:10], "outage_hours"] == 1


def test_short_gaps_interpolated_long_gaps_from_last_week(ds):
    assert (ds.fill_kind.loc[SHORT_GAP[0] : SHORT_GAP[1], B] == INTERP).all()
    assert (ds.fill_kind.loc[LONG_GAP[0] : LONG_GAP[1], B] == SEASONAL).all()
    week_before = ds.clean.loc["2016-06-24 00:00":"2016-06-25 05:00", B].to_numpy()
    np.testing.assert_array_equal(ds.clean.loc[LONG_GAP[0] : LONG_GAP[1], B].to_numpy(), week_before)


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


# ---------------------------------------------------------------- day-level rule


@pytest.mark.parametrize(
    "building, day",
    [(A, ZERO_HOUR[:10]), (B, SHORT_GAP[0][:10]), (B, FLATLINE[0][:10]), (B, FLATLINE[1][:10]),
     (B, MIDNIGHT_GAP[0][:10]), (A, OUTAGE_HOUR[:10]), (D, COARSE_STUCK[0][:10])],
)
def test_broken_day_never_a_target(ds, building, day):
    assert not has_window(ds, building, day)


def test_kept_targets_are_complete_real_days(ds):
    assert np.isnan(ds.Y_true).sum() == ds.windows["n_unscored_y"].sum()  # only clock-change slots
    assert not np.isnan(ds.Y).any()
    assert has_window(ds, B, FLOOR_RUN[0][:10]) or ds.days.loc[FLOOR_RUN[0][:10], "split"] is None
    assert ds.windows_dropped["windows"].sum() > 0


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


@pytest.mark.parametrize("issue", ["2017-05-10", "2016-11-01", "2017-01-01", "2017-04-01", "2017-10-31"])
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


def test_training_targets_end_before_validation(ds):
    train = ds.training_set()
    assert (train.index["split"] == "memory").all()
    assert (train.index["issue_time"] + pd.Timedelta(hours=24)).max() <= SPLITS["validation"][0]
    assert not np.isnan(train.Y).any() and not np.isnan(train.X).any()


def test_inputs_carry_no_targets(ds):
    assert {f.name for f in fields(Inputs)} == {"index", "X"}
    with pytest.raises(ValueError):
        ds.inputs("memory")
    cal, gt = ds.calibration_set(), ds.ground_truth("calibration")
    np.testing.assert_array_equal(cal.Y_true, gt.Y_true)
    assert np.isnan(gt.Y_true).sum() == gt.index["n_unscored_y"].sum()
    assert (ds.inputs("calibration").index.index == gt.index.index).all()


def test_day_tags(ds):
    d = ds.days
    assert d.loc["2016-12-26", "day_type"] == "holiday" and d.loc["2016-12-26", "is_bank_holiday"]
    assert d.loc["2016-11-12", "day_type"] == "weekend"
    assert d.loc["2016-11-15", "term"] == "term1" and d.loc["2016-08-15", "term"] == "vacation"
    assert {"dow", "day_type", "term", "is_dst_change", "outage_hours"} <= set(ds.windows.columns)


def test_same_config_same_data(ds, frames):
    again = build(*frames)
    np.testing.assert_array_equal(ds.X, again.X)
    np.testing.assert_array_equal(ds.Y, again.Y)
    np.testing.assert_array_equal(ds.Y_true, again.Y_true)
    pd.testing.assert_frame_equal(ds.windows, again.windows)
