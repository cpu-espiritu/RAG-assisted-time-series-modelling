"""Pilot mode: 2016-only target days, with 672 h of history, cut from the shared Dataset.

Every pilot method forecasts exactly the same building-days. The 168 h history is the last 168
columns of the 672 h window, so a difference between the two can only come from the history length.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from src.data.loader import Dataset, GroundTruth, Inputs
from src.data.memory import GrowingMemory, growing_memory
from src.data.windowing import WindowSpec, make_windows

HOURS_PER_DAY = 24


@dataclass(frozen=True)
class PilotData:
    inputs: Inputs  # what a method may see
    truth: GroundTruth  # for src/eval only
    days: pd.DataFrame  # calendar tags per date (known in advance), up to the last pilot day
    memory: GrowingMemory  # past days to look up, read with memory.at(issue_time)

    def take(self, rows) -> PilotData:
        """A subset of windows, for quick checks."""
        index = self.inputs.index.iloc[rows].reset_index(drop=True)
        truth = GroundTruth(index.copy(), self.truth.Y_true[rows])
        return PilotData(Inputs(index, self.inputs.X[rows]), truth, self.days, self.memory)


def pilot_windows(ds: Dataset, cfg: dict) -> PilotData:
    """Build the pilot windows and memory from the `targets`, `window` and `memory` sections of configs/pilot.yaml."""
    start, end = pd.Timestamp(cfg["targets"]["start"]), pd.Timestamp(cfg["targets"]["end"])
    if end < start:
        raise ValueError("pilot targets end before they start")
    held_back = ds.days.index[ds.days["split"].isin(["calibration", "test"])].min()
    if end >= held_back:
        raise ValueError(f"pilot targets must end before {held_back.date()}: 2017 is held back until after the pilot")

    # Cut the tables first, so no 2017 hour is even in reach below.
    days = ds.days.loc[:end].copy()
    hours = slice(0, HOURS_PER_DAY * len(days))
    days["split"] = [("pilot" if d >= start else None) for d in days.index]
    index, X, _, Y_true, _ = make_windows(
        ds.clean.iloc[hours],
        ds.truth.iloc[hours],
        ds.fill_kind.iloc[hours],
        days,
        WindowSpec(**cfg["window"]),
        ds.clock_change.to_numpy()[hours],
    )

    # The loader's own 168 h rule must hold too, so the short history is never too gappy either.
    passed = pd.MultiIndex.from_frame(ds.windows[["building", "date"]])
    ok = pd.MultiIndex.from_frame(index[["building", "date"]]).isin(passed)
    index = index[ok].reset_index(drop=True)
    truth = GroundTruth(index.copy(), Y_true[ok])
    memory = growing_memory(ds, cfg["memory"], end)
    return PilotData(Inputs(index, X[ok]), truth, days.drop(columns="split"), memory)
