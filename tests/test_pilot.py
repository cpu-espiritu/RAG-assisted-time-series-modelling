"""Pilot mode, scoring and baselines, on made-up data (no data/, no model download)."""

import numpy as np
import pandas as pd
import pytest

from src.data.calendar_features import tag_days
from src.data.pilot import pilot_windows
from src.eval.metrics import pit_counts, score_days
from src.eval.summary import event_table, per_building, ratio_table, t2_table
from src.models.chronos2 import chronos2, make_inputs
from src.models.seasonal_naive import seasonal_naive
from src.run import forecast, report, run, tidy
from tests.test_data import CALENDAR, TZ, A, B, build, make_raw

LEVELS = [round(0.05 * i, 2) for i in range(1, 20)]
CFG = {
    "targets": {"start": "2016-01-01", "end": "2016-12-31"},
    "window": {"input_hours": 672, "output_hours": 24, "issue_hour": 0, "max_filled_input_hours": 96},
    "memory": {"input_hours": 168, "output_hours": 24, "issue_hour": 0, "max_filled_input_hours": 24},
    "quantiles": LEVELS,
    "chronos2": {"batch_size": 64},
    "methods": [
        {"name": "seasonal_naive", "model": "seasonal_naive"},
        {"name": "chronos2_168", "model": "chronos2", "history_hours": 168, "calendar": False},
        {"name": "chronos2_672_cal", "model": "chronos2", "history_hours": 672, "calendar": True},
    ],
    "t2": {"min_ratio": 1.25, "bootstrap": 50, "seed": 0},
    "diagnostics": {"worst_share": 0.1, "near_before": 1, "near_after": 7, "width": 80, "bins": 5, "min_days": 10},
}


class FakePipeline:
    """Stands in for Chronos-2: repeats the last day, and keeps what it was given."""

    def predict_quantiles(self, inputs, prediction_length, quantile_levels, batch_size, cross_learning):
        assert cross_learning is False
        self.inputs = inputs
        spread = np.asarray(quantile_levels) - 0.5
        return [(w["target"][-prediction_length:, None] + spread)[None] for w in inputs], None


@pytest.fixture(scope="module")
def frames():
    return make_raw()


@pytest.fixture(scope="module")
def ds(frames):
    return build(*frames)


@pytest.fixture(scope="module")
def pilot(ds):
    return pilot_windows(ds, CFG)


# ---------------------------------------------------------------- pilot mode and leakage


def test_no_2017_day_anywhere(pilot):
    idx = pilot.inputs.index
    assert idx["date"].max() == pd.Timestamp("2016-12-31") and pilot.days.index.max() == pd.Timestamp("2016-12-31")
    assert idx["date"].min() == pd.Timestamp("2016-01-29")  # the first day with 28 days before it


def test_2017_targets_are_refused(ds):
    with pytest.raises(ValueError, match="2017"):
        pilot_windows(ds, {**CFG, "targets": {"start": "2016-01-01", "end": "2017-01-01"}})


def test_short_history_is_the_loaders_own_window(ds, pilot):
    w = ds.windows.reset_index(drop=True)
    pos = pd.Series(w.index, index=pd.MultiIndex.from_frame(w[["building", "date"]]))
    rows = pos.loc[pd.MultiIndex.from_frame(pilot.inputs.index[["building", "date"]])].to_numpy()
    np.testing.assert_array_equal(pilot.inputs.X[:, -168:], ds.X[rows])
    np.testing.assert_array_equal(pilot.truth.Y_true, ds.Y_true[rows])


@pytest.mark.parametrize("issue", ["2016-05-31", "2016-11-01", "2016-12-27"])
def test_changing_the_future_changes_no_forecast(frames, pilot, issue):
    raw, meta = frames
    local = raw.index.tz_localize("UTC").tz_convert(TZ).tz_localize(None)
    future = raw.copy()
    future.loc[np.asarray(local >= pd.Timestamp(issue))] *= 1.37
    changed = pilot_windows(build(future, meta), CFG)
    for b in (A, B):
        i, j = (
            np.flatnonzero((p.inputs.index["building"] == b) & (p.inputs.index["date"] == issue))[0]
            for p in (pilot, changed)
        )
        assert not np.array_equal(pilot.truth.Y_true[i], changed.truth.Y_true[j])  # the change did happen
        np.testing.assert_array_equal(pilot.inputs.X[i], changed.inputs.X[j])
        np.testing.assert_array_equal(
            seasonal_naive(pilot.inputs.X[[i]], LEVELS), seasonal_naive(changed.inputs.X[[j]], LEVELS)
        )


# ---------------------------------------------------------------- day tags


def test_unusual_day_tags():
    d = tag_days(pd.date_range("2016-01-01", "2016-12-31"), CALENDAR, TZ)
    back = [str(x.date()) for x in d.index[d["is_first_day_back"]]]
    assert back == ["2016-01-04", "2016-03-31", "2016-05-03", "2016-05-31", "2016-08-30"]
    assert d.loc["2016-03-25":"2016-03-31", "event_id"].eq("2016-03-25").all()
    assert d.loc["2016-04-01", "event_id"] == "" and not d.loc["2016-04-01", "is_unusual"]
    assert d.loc["2016-01-29":, "event_id"].replace("", np.nan).nunique() == 5


def test_day_back_after_a_weekend_joins_the_holidays_event():
    d = tag_days(pd.date_range("2016-03-01", "2016-03-31"), {"bank_holidays": ["2016-03-11"]}, TZ)  # a Friday
    assert d.loc["2016-03-14", "is_first_day_back"] and d.loc["2016-03-14", "event_id"] == "2016-03-11"
    assert not d.loc["2016-03-12", "is_unusual"]


# ---------------------------------------------------------------- metrics


def test_scores_by_hand():
    levels = np.array(LEVELS)
    y = np.full((1, 24), 10.0)
    q = np.tile(100 * levels, (1, 24, 1))  # 5, 10, ..., 95: median 50
    s = score_days(y, q, levels).iloc[0]
    assert s["mae"] == pytest.approx(40) and s["sq_err"] == pytest.approx(1600)
    by_hand = 2 * np.mean([p * (10 - 100 * p) if 100 * p < 10 else (1 - p) * (100 * p - 10) for p in levels])
    assert s["crps"] == pytest.approx(by_hand)
    assert (s["cov50"], s["cov80"], s["cov90"]) == (0, 1, 1)  # 25-75 misses; 10-90 and 5-95 include 10
    assert s["width80"] == pytest.approx(80) and s["winkler80"] == pytest.approx(80)
    assert s["winkler50"] == pytest.approx(50 + 2 / 0.5 * 15)


def test_clock_change_hour_is_not_scored():
    y = np.full((1, 24), 10.0)
    q = np.full((1, 24, 19), 12.0)
    q[0, 1] = 999.0
    y[0, 1] = np.nan
    s = score_days(y, q, LEVELS).iloc[0]
    assert s["n_hours"] == 23 and s["mae"] == pytest.approx(2)
    assert pit_counts(y, q).sum() == 23


def test_nan_forecast_is_an_error():
    with pytest.raises(ValueError, match="NaN"):
        score_days(np.ones((1, 24)), np.full((1, 24, 19), np.nan), LEVELS)


def test_pit_is_flat_for_an_honest_forecast():
    y = np.random.default_rng(0).uniform(size=(2000, 24))
    counts = pit_counts(y, np.tile(np.array(LEVELS), (2000, 24, 1)))
    assert len(counts) == 20 and np.allclose(counts / counts.sum(), 0.05, atol=0.005)


# ---------------------------------------------------------------- models


def test_seasonal_naive_median_is_last_week():
    X = np.random.default_rng(0).normal(100, 10, (3, 672))
    q = seasonal_naive(X, LEVELS)
    assert q.shape == (3, 24, 19)
    np.testing.assert_allclose(q[..., 9], X[:, 504:528])
    assert (np.diff(q, axis=-1) >= 0).all()


def test_calendar_input_adds_only_the_tag(pilot):
    rows = np.flatnonzero(pilot.inputs.index["date"] == "2016-05-30")[:1]  # a bank holiday Monday
    p = pilot.take(rows)
    X, issue = p.inputs.X[:, -168:], p.inputs.index["issue_time"]
    off, on = make_inputs(X, issue, None)[0], make_inputs(X, issue, p.days["is_nonworking"])[0]
    np.testing.assert_array_equal(off["target"], on["target"])
    assert set(off) == {"target"} and set(on) == {"target", "past_covariates", "future_covariates"}
    past, future = on["past_covariates"]["is_nonworking"], on["future_covariates"]["is_nonworking"]
    assert len(past) == 168 and (future == 1).all() and len(future) == 24
    np.testing.assert_array_equal(past.reshape(7, 24)[:, 0], [0, 0, 0, 0, 0, 1, 1])  # Mon to Sun


def test_history_length_reaches_the_model(pilot):
    p, fake = pilot.take(np.arange(3)), FakePipeline()
    for hours in (168, 672):
        q = chronos2(fake, p.inputs.X, p.inputs.index["issue_time"], LEVELS, history_hours=hours)
        assert q.shape == (3, 24, 19) and all(len(w["target"]) == hours for w in fake.inputs)


def test_tidy_orders_quantiles_and_clips_at_zero():
    np.testing.assert_array_equal(tidy(np.array([[[3.0, -1.0, 2.0]]])), [[[0.0, 2.0, 3.0]]])


# ---------------------------------------------------------------- summaries and runner


def test_t2_picks_best_on_all_days_and_uses_within_building_ratios():
    rows = [
        {"method": m, "building": b, "date": pd.Timestamp("2016-05-01") + pd.Timedelta(days=d),
         "is_unusual": d == 9, "event_id": "2016-05-10" if d == 9 else "", "mean_load": size, "sq_err": 1.0,
         "crps": size * (u if d == 9 else o),
         **{c: 1.0 for c in ["mae"] + [f"{k}{p}" for p in (50, 80, 90) for k in ("cov", "width", "winkler")]}}
        for m, o, u in [("good", 1.0, 1.5), ("bad", 3.0, 3.0)] for b, size in [("x", 1), ("y", 100)] for d in range(10)
    ]
    scores = pd.DataFrame(rows)
    pb = per_building(scores)
    t2 = t2_table(pb, ratio_table(pb), ["good", "bad"], CFG["t2"]).set_index("method")
    assert t2.loc["good", "best_chronos2"] and not t2.loc["bad", "best_chronos2"]
    assert t2.loc["good", "median_ratio"] == pytest.approx(1.5) and t2.loc["good", "passes"]
    assert t2.loc["bad", "median_ratio"] == pytest.approx(1.0) and not t2.loc["bad", "passes"]
    assert event_table(scores, pb).set_index("method").loc["good", "ratio"] == pytest.approx(1.5)


def test_runner_scores_every_method_on_the_same_days(pilot, tmp_path):
    run(CFG, pilot, tmp_path, FakePipeline())
    tables = report(CFG, tmp_path, plots=False)
    s = pd.read_csv(tmp_path / "scores.csv", parse_dates=["date"])
    assert s["date"].max() < pd.Timestamp("2017-01-01")
    days = {m: set(zip(g["building"], g["date"])) for m, g in s.groupby("method")}
    assert len(days) == 3 and all(d == days["seasonal_naive"] for d in days.values())
    unusual = tables["summary"].query("days == 'unusual'")
    assert (unusual["n_events"] == 5).all() and tables["t2"]["best_chronos2"].sum() == 1


def test_unknown_model_is_refused(pilot):
    with pytest.raises(ValueError, match="unknown model"):
        forecast({"model": "nope"}, pilot, CFG, None)
