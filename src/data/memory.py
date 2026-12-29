"""Growing memory: the past days a retrieval method may look up when it makes a forecast.

Think of a diary per building with one finished day added every night. A forecast issued at midnight
may read every day whose 24 h had ended by then, and nothing later. The rule is the same for a
building's own days and for days borrowed from other buildings.

The only way to read the diary is GrowingMemory.at(issue_time), so a method can't see a later day by
forgetting to filter. Looking days up is all this is for: models with fitted weights train on
Dataset.training_set(), which never grows.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.data.loader import Dataset
from src.data.windowing import WindowSpec, make_windows


@dataclass(frozen=True)
class MemoryBank:
    """The days visible at one issue time, oldest first, all buildings together. Row i of index, X
    and Y is the same day.

    index: building, date, ends (when the day's 24 h finished), has_input, and the day tags.
    X: the hours before that day (what Set A compares). NaN where has_input is False.
    Y: the day itself, always complete.
    """

    index: pd.DataFrame
    X: np.ndarray
    Y: np.ndarray


class GrowingMemory:
    """Every complete day up to last_day, handed out only through at()."""

    def __init__(self, index: pd.DataFrame, X: np.ndarray, Y: np.ndarray, last_day: pd.Timestamp):
        order = index.sort_values(["ends", "building"], kind="stable").index.to_numpy()
        self._index = index.loc[order].reset_index(drop=True)
        self._X, self._Y = X[order], Y[order]
        # at() returns views, so one method writing to them would change every later forecast.
        self._X.setflags(write=False)
        self._Y.setflags(write=False)
        self._ends = self._index["ends"].to_numpy()
        self.last_day = last_day

    def at(self, issue_time) -> MemoryBank:
        """The days whose 24 h had ended by issue_time. Yesterday counts: it ends exactly at midnight."""
        issue_time = pd.Timestamp(issue_time)
        if issue_time >= self.last_day + pd.Timedelta(days=1):
            raise ValueError(f"issue time {issue_time} is after the memory's last day, {self.last_day.date()}")
        # Sorted by end time, so the visible days are always the first n rows.
        n = int(np.searchsorted(self._ends, issue_time.to_datetime64(), side="right"))
        return MemoryBank(self._index.iloc[:n].copy(), self._X[:n], self._Y[:n])


def growing_memory(ds: Dataset, window: dict, end=None) -> GrowingMemory:
    """Build the memory from the shared hourly tables, up to and including the day `end`.

    window: WindowSpec fields. input_hours is how much load before each day Set A can compare.

    Days without a usable input (the first week of 2016, or a gappy week before) are kept, because
    Set B matches on the calendar and doesn't need one. A day with a missing or flagged hour is never
    kept: its future would have holes.
    """
    # Cut the tables first, so nothing after `end` is even in reach below.
    days = ds.days.loc[:end].copy()
    hours = slice(0, 24 * len(days))
    days["split"] = "memory"  # make_windows skips days without a split; the memory uses them all
    spec = WindowSpec(**window)
    index, X, Y, _, _ = make_windows(
        ds.clean.iloc[hours],
        ds.truth.iloc[hours],
        ds.fill_kind.iloc[hours],
        days,
        spec,
        ds.clock_change.to_numpy()[hours],
        keep_without_input=True,
    )
    index = index.drop(columns="split")
    index.insert(3, "ends", index["issue_time"] + pd.Timedelta(hours=spec.output_hours))
    index.insert(4, "has_input", ~np.isnan(X).any(axis=1))
    return GrowingMemory(index, X, Y, days.index[-1])
