"""Split each forecast day into memory / validation / calibration / test, using configs/splits.yaml."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import yaml

# Chronological order. A split must end before the next one starts.
SPLITS = ("memory", "validation", "calibration", "test")


def parse_splits(raw: dict) -> dict[str, tuple[pd.Timestamp, pd.Timestamp]]:
    """Turn the YAML mapping into {split: (first_day, last_day)} and check it is well formed."""
    if set(raw) != set(SPLITS):
        raise ValueError(f"splits must be exactly {SPLITS}, got {sorted(raw)}")
    ranges = {name: (pd.Timestamp(raw[name]["start"]), pd.Timestamp(raw[name]["end"])) for name in SPLITS}
    for name, (start, end) in ranges.items():
        if end < start:
            raise ValueError(f"split {name!r} ends before it starts")
    for earlier, later in zip(SPLITS, SPLITS[1:]):
        if ranges[later][0] <= ranges[earlier][1]:
            raise ValueError(f"split {later!r} must start after {earlier!r} ends (overlap or wrong order)")
    return ranges


def load_splits(path: str | Path) -> dict[str, tuple[pd.Timestamp, pd.Timestamp]]:
    return parse_splits(yaml.safe_load(Path(path).read_text()))


def assign_split(dates: pd.DatetimeIndex, splits: dict[str, tuple[pd.Timestamp, pd.Timestamp]]) -> pd.Series:
    """Split name for each date, or None for days outside every split."""
    labels = np.full(len(dates), None, dtype=object)
    for name, (start, end) in splits.items():
        labels[(dates >= start) & (dates <= end)] = name
    return pd.Series(labels, index=dates, name="split", dtype=object)
