"""The T2 follow-up checks, on small tables worked out by hand."""

import numpy as np
import pandas as pd
import pytest

from src.eval.diagnostics import (
    add_groups, percentage_error, position, position_tables, range_correlation, range_fifths, range_widening, worst_mix,
)
from src.eval.summary import per_building

CFG = {"worst_share": 0.1, "near_before": 1, "near_after": 7, "width": 80, "bins": 5, "min_days": 10}
BOOT = {"bootstrap": 50, "seed": 0}
HOLIDAYS = {  # date: event. Easter with a day back, a one-day holiday with one, and Christmas cut off
    "2016-03-25": "2016-03-25", "2016-03-26": "2016-03-25", "2016-03-30": "2016-03-25",
    "2016-05-02": "2016-05-02", "2016-12-24": "2016-12-24", "2016-12-31": "2016-12-24",
}
BACK = {"2016-03-31": "2016-03-25", "2016-05-03": "2016-05-02"}


def table(dates, building="x", method="m", **cols):
    d = pd.DataFrame({"method": method, "building": building, "date": pd.DatetimeIndex(dates)})
    key = d["date"].dt.strftime("%Y-%m-%d")
    d["dow"] = d["date"].dt.dayofweek
    d["event_id"] = key.map(HOLIDAYS | BACK).fillna("")
    d["is_unusual"] = d["event_id"] != ""
    d["day_type"] = np.select([key.isin(list(HOLIDAYS)), d["dow"] >= 5], ["holiday", "weekend"], "workday")
    base = {"n_hours": 24, "mean_load": 10.0, "mae": 1.0, "crps": 1.0, "sq_err": 1.0}
    base |= {f"{k}{p}": 1.0 for p in (50, 80, 90) for k in ("cov", "width", "winkler")}
    return d.assign(**(base | cols))


def test_position_in_each_kind_of_event():
    s = table([*HOLIDAYS, *BACK, "2016-06-01"])
    got = dict(zip(s["date"].dt.strftime("%Y-%m-%d"), position(s)))
    assert got == {
        "2016-03-25": "first_day_off", "2016-03-26": "middle_days", "2016-03-30": "middle_days", "2016-03-31": "first_day_back",
        "2016-05-02": "first_day_off", "2016-05-03": "first_day_back",  # a one-day holiday has no middle
        "2016-12-24": "first_day_off", "2016-12-31": "middle_days",  # no day back inside 2016
        "2016-06-01": "",
    }


def test_near_event_days_are_ordinary_days_around_an_event():
    s = add_groups(table(pd.date_range("2016-04-28", "2016-05-14")), CFG).set_index("date")["group"]
    near = [str(d.date()) for d in s.index[s == "near_event"]]
    assert near == ["2016-05-01"] + [f"2016-05-{d:02d}" for d in range(4, 11)]  # 1 before, 7 after 3 May
    assert s["2016-04-30"] == "ordinary_weekend" and s["2016-05-11"] == "ordinary_workday"


@pytest.mark.parametrize("n, expected", [(10, 1), (11, 2), (30, 3), (33, 4)])
def test_worst_days_are_ten_percent_rounded_up_even_when_tied(n, expected):
    s = add_groups(table(pd.date_range("2016-06-01", periods=n)), CFG)  # every score is the same
    assert s["is_worst"].sum() == expected and s["is_worst"].iloc[:expected].all()


def test_worst_mix_against_chance():
    dates = pd.date_range("2016-05-02", periods=20)  # 2 unusual days of 20, and 2 worst days
    crps = np.ones(20)
    crps[[0, 15]] = 9.0  # the bank holiday and one ordinary day
    # A big building must not take the worst days of a small one.
    s = add_groups(pd.concat([table(dates, crps=crps), table(dates, "big", crps=1000 * crps)], ignore_index=True), CFG)
    t = worst_mix(s).set_index("group")
    assert t.loc["unusual", ["n_days", "n_worst"]].tolist() == [4, 2]
    assert t.loc["unusual", "share_of_worst"] == pytest.approx(0.5) and t.loc["unusual", "lift"] == pytest.approx(5)
    assert t.loc["first_day_off", "share_in_worst"] == 1 and t.loc["first_day_back", "share_in_worst"] == 0
    leaves = t.drop(["unusual", "ordinary"])
    assert leaves["n_days"].sum() == 40 and leaves["n_worst"].sum() == 4


def test_a_range_that_knows_its_error():
    dates, x = pd.date_range("2016-06-01", periods=20), np.arange(1.0, 21.0)
    good = table(dates, width80=x, mae=x**2)
    bad = table(dates, method="bad", width80=x, mae=-x + 30)
    flat = table(dates, method="flat", width80=1.0, mae=x)
    s = add_groups(pd.concat([good, bad, flat], ignore_index=True), CFG)
    r = range_correlation(s, CFG, BOOT).set_index(["method", "days"])
    assert r.loc[("m", "all"), "spearman"] == pytest.approx(1) and r.loc[("bad", "all"), "spearman"] == pytest.approx(-1)
    assert r.loc[("flat", "all"), "n_buildings"] == 0  # a constant range has no ranking
    assert r.loc[("m", "unusual"), "n_buildings"] == 0  # too few days
    f = range_fifths(s, CFG).query("method == 'm'")
    assert f["bin"].tolist() == [0, 1, 2, 3, 4] and f["rel_mae"].is_monotonic_increasing
    assert f["rel_width"].iloc[0] == pytest.approx(2.5 / 10.5)  # days 1-4 against the average day


def test_range_widening_is_within_building():
    dates = ["2016-05-02", "2016-06-01", "2016-06-02"]
    s = pd.concat([table(dates, b, width80=[k * 2, k, k], mae=[k * 3, k, k]) for b, k in (("x", 1.0), ("y", 50.0))], ignore_index=True)
    w = range_widening(per_building(s), CFG, BOOT).iloc[0]
    assert w["width_ratio"] == pytest.approx(2) and w["mae_ratio"] == pytest.approx(3)


def test_position_ratios():
    dates = ["2016-03-25", "2016-03-26", "2016-03-30", "2016-03-31", "2016-05-02", "2016-06-01", "2016-06-02"]
    s = add_groups(table(dates, crps=[4.0, 6, 10, 2, 8, 1, 3]), CFG)  # ordinary days average 2
    by_position, by_date = position_tables(s, per_building(s), BOOT)
    t = by_position.set_index(["event_id", "position"])["ratio"]
    assert t["all", "first_day_off"] == pytest.approx(3) and t["2016-03-25", "first_day_off"] == pytest.approx(2)
    assert t["all", "middle_days"] == pytest.approx(4) and t["all", "first_day_back"] == pytest.approx(1)
    assert by_date["ratio"].tolist() == pytest.approx([2, 3, 5, 1, 4])


def test_percentage_error_divides_totals():
    dates = ["2016-05-02", "2016-05-03", "2016-06-01", "2016-06-02"]
    x = table(dates, n_hours=[24, 24, 24, 12], mean_load=[1.0, 9, 10, 40], mae=[1.0, 1, 1, 4])
    empty = table(dates, "empty", mean_load=[0.0, 0, 10, 10])  # no load on its unusual days
    p = percentage_error(pd.concat([x, empty], ignore_index=True), BOOT).iloc[0]
    assert p["pct_unusual"] == pytest.approx(2 / 10)  # not the mean of 100% and 11%
    assert p["pct_ordinary"] == pytest.approx((24 + 48) / (240 + 480))  # the short day counts for less
    assert p["pct_ratio"] == pytest.approx(2) and (p["n_buildings"], p["n_left_out"]) == (1, 1)
