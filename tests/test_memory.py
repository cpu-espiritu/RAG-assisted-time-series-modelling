"""Leakage and unit tests for the growing memory, on the made-up site from test_data.py."""

import numpy as np
import pandas as pd
import pytest

from src.data.memory import growing_memory
from src.data.pilot import pilot_windows
from tests.test_data import FLATLINE, LONG_GAP, TZ, ZERO_HOUR, A, B, D, build, make_raw
from tests.test_pilot import CFG

WINDOW = CFG["memory"]
DAY = pd.Timedelta(days=1)


@pytest.fixture(scope="module")
def frames():
    return make_raw()


@pytest.fixture(scope="module")
def ds(frames):
    return build(*frames)


@pytest.fixture(scope="module")
def memory(ds):
    return growing_memory(ds, WINDOW)


def dates(bank, building: str) -> set[str]:
    return set(bank.index.loc[bank.index["building"] == building, "date"].dt.strftime("%Y-%m-%d"))


# ---------------------------------------------------------------- leakage


@pytest.mark.parametrize("issue", ["2016-01-02", "2016-05-31", "2016-11-01", "2016-12-27", "2017-04-01", "2017-12-31"])
def test_every_day_has_ended_by_the_issue_time(memory, issue):
    bank, issue = memory.at(issue), pd.Timestamp(issue)
    assert len(bank.index) == len(bank.X) == len(bank.Y) > 0
    assert (bank.index["date"] + DAY <= issue).all() and (bank.index["ends"] == bank.index["date"] + DAY).all()
    assert bank.index["date"].max() == issue - DAY  # yesterday is in, today is not


def test_a_day_is_visible_only_once_its_last_hour_is_over(memory):
    assert "2016-05-30" not in dates(memory.at("2016-05-30 23:00"), A)
    assert "2016-05-30" in dates(memory.at("2016-05-31 00:00"), A)


@pytest.mark.parametrize("issue", ["2016-05-31", "2016-11-01", "2016-12-27"])
def test_changing_the_future_changes_nothing_in_memory(frames, memory, issue):
    raw, meta = frames
    local = raw.index.tz_localize("UTC").tz_convert(TZ).tz_localize(None)
    future = raw.copy()
    future.loc[np.asarray(local >= pd.Timestamp(issue))] *= 1.37
    changed_memory = growing_memory(build(future, meta), WINDOW)
    before, after = memory.at(issue), changed_memory.at(issue)
    pd.testing.assert_frame_equal(before.index, after.index)
    np.testing.assert_array_equal(before.X, after.X)
    np.testing.assert_array_equal(before.Y, after.Y)
    later = pd.Timestamp(issue) + DAY  # one day on, the change is visible: the test can fail
    assert not np.array_equal(memory.at(later).Y, changed_memory.at(later).Y)


def test_pilot_memory_holds_no_2017_day(ds):
    memory = pilot_windows(ds, CFG).memory
    assert memory.last_day == pd.Timestamp("2016-12-31")
    assert memory._index["date"].max() == pd.Timestamp("2016-12-31")
    memory.at("2016-12-31")
    with pytest.raises(ValueError, match="last day"):
        memory.at("2017-01-01")


def test_cutting_the_memory_short_changes_no_earlier_day(ds, memory):
    short = growing_memory(ds, WINDOW, "2016-12-31").at("2016-12-31")
    full = memory.at("2016-12-31")
    pd.testing.assert_frame_equal(short.index, full.index)
    np.testing.assert_array_equal(short.X, full.X)
    np.testing.assert_array_equal(short.Y, full.Y)


# ---------------------------------------------------------------- what it holds


def test_memory_only_grows(memory):
    early, late = memory.at("2016-11-01"), memory.at("2016-12-27")
    n = len(early.index)
    assert len(late.index) > n
    pd.testing.assert_frame_equal(late.index.iloc[:n], early.index)
    np.testing.assert_array_equal(late.Y[:n], early.Y)
    assert {"2016-12-24", "2016-12-25", "2016-12-26"} <= dates(late, A)  # the fixed Jan-Oct bank had none


def test_first_week_is_kept_without_an_input(memory):
    bank = memory.at("2016-01-10")
    first_week = (bank.index["date"] < "2016-01-08").to_numpy()
    assert {f"2016-01-0{d}" for d in range(1, 8)} <= dates(bank, A)
    assert not bank.index.loc[first_week, "has_input"].any() and np.isnan(bank.X[first_week]).all()
    assert bank.index.loc[~first_week, "has_input"].all()
    assert not np.isnan(bank.Y).any()


def test_gappy_input_is_blanked_but_the_day_stays(memory, ds):
    # B's 30 h gap from 1 Jul is filled from a week earlier, which is over the 24 h limit
    bank = memory.at("2016-08-01")
    row = ((bank.index["building"] == B) & (bank.index["date"] == "2016-07-04")).to_numpy()
    assert row.sum() == 1 and not bank.index.loc[row, "has_input"].any() and np.isnan(bank.X[row]).all()
    assert not ((ds.windows["building"] == B) & (ds.windows["date"] == "2016-07-04")).any()


def test_broken_days_never_enter_memory(memory):
    bank = memory.at("2017-12-31")
    assert ZERO_HOUR[:10] not in dates(bank, A)
    assert not {LONG_GAP[0][:10], LONG_GAP[1][:10], FLATLINE[0][:10], FLATLINE[1][:10]} & dates(bank, B)
    assert not np.isnan(bank.Y).any()


def test_days_with_an_input_are_the_loaders_own_windows(ds, memory):
    bank = memory.at("2017-12-31")
    has = bank.index["has_input"].to_numpy()
    w = ds.windows.reset_index(drop=True)
    w = w[w["date"] < "2017-12-31"]
    pos = pd.Series(w.index, index=pd.MultiIndex.from_frame(w[["building", "date"]]))
    assert has.sum() == len(w)
    rows = pos.loc[pd.MultiIndex.from_frame(bank.index.loc[has, ["building", "date"]])].to_numpy()
    np.testing.assert_array_equal(bank.X[has], ds.X[rows])
    np.testing.assert_array_equal(bank.Y[has], ds.Y[rows])


def test_every_building_is_there_with_its_day_tags(memory):
    bank = memory.at("2016-12-27")
    assert set(bank.index["building"]) == {A, B, D}
    assert {"day_type", "dow", "term", "event_id"} <= set(bank.index.columns) and "split" not in bank.index.columns


def test_a_method_cannot_change_the_memory(memory):
    bank = memory.at("2016-06-01")
    for values in (bank.X, bank.Y):
        with pytest.raises(ValueError):
            values[0, 0] = 0.0
    bank.index["building"] = "changed"
    assert set(memory.at("2016-06-01").index["building"]) == {A, B, D}
