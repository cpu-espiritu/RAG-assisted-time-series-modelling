"""Cut every building's series into the same (168 h in, 24 h out) windows, issued at local midnight."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

# How each hour of the clean series was obtained (see loader.fill_gaps).
REAL, INTERP, SEASONAL, MISSING = 0, 1, 2, 3


@dataclass(frozen=True)
class WindowSpec:
    input_hours: int = 168
    output_hours: int = 24
    issue_hour: int = 0
    max_filled_input_hours: int = 24


def no_lookahead(seg: np.ndarray, kind: np.ndarray) -> np.ndarray:
    """Remove interpolation that reaches past the end of a segment.

    A short gap is interpolated between the values on either side of it. If the gap runs up to the
    segment's last hour, the right-hand value lies after the segment (for an input window: after
    the issue time). Those trailing hours are forward-filled from the last value before the gap.
    """
    if len(kind) == 0 or kind[-1] != INTERP:
        return seg
    j = len(kind) - 1
    while j >= 0 and kind[j] == INTERP:
        j -= 1
    seg = seg.copy()
    seg[j + 1 :] = seg[j] if j >= 0 else np.nan
    return seg


def make_windows(
    clean: pd.DataFrame,
    truth: pd.DataFrame,
    kind: pd.DataFrame,
    days: pd.DataFrame,
    spec: WindowSpec,
    clock_change: np.ndarray | None = None,
    keep_without_input: bool = False,
) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, np.ndarray, pd.DataFrame]:
    """Build every window once, for all methods.

    clean / truth / kind: hourly local wall-clock grid (24 rows per day), one column per building.
    days: one row per local date with a "split" column (None = unused) and the day tags.
    clock_change: hourly booleans, True for the slot that isn't one normal hour when clocks change.

    Returns (index, X, Y, Y_true, dropped):
      X       (n, input_hours)  clean input, ends the hour before the issue time
      Y       (n, output_hours) complete target day: Y_true with the clock-change slot filled
                                 (training and memory futures, so analogs have no holes)
      Y_true  (n, output_hours) real readings of the target day; NaN only in a clock-change slot
      dropped windows not built, counted per split and reason

    Rules, the same for every method and every split:
      target: every hour except a clock-change slot must be observed and unflagged, otherwise a
              broken day could become a neighbour, a calibration error or a scored target.
              A clock change is not a fault, so that day keeps its other 23 scored hours;
      input:  no gaps left after filling, and at most `max_filled_input_hours` of week-earlier fill.

    keep_without_input: keep a day that fails only the input rule, or is too early to have a full
    input, with an all-NaN X row. For the growing memory, where Set B needs the day but not its input.
    """
    if len(clean) != 24 * len(days) or clean.index[0] != days.index[0]:
        raise ValueError("clean must be a 24-slots-per-day grid starting on the first day of `days`")
    L, H, h0 = spec.input_hours, spec.output_hours, spec.issue_hour
    n_hours = len(clean)
    cc_all = np.zeros(n_hours, dtype=bool) if clock_change is None else np.asarray(clock_change, dtype=bool)

    rows, xs, ys, yts, drops = [], [], [], [], []
    for b in clean.columns:
        c = clean[b].to_numpy(dtype=float)
        t = truth[b].to_numpy(dtype=float)
        k = kind[b].to_numpy()
        for i, (date, split) in enumerate(days["split"].items()):
            if split is None or pd.isna(split):
                continue
            p = i * 24 + h0  # issue position
            has_history = p - L >= 0
            if p + H > n_hours or not (has_history or keep_without_input):
                continue
            yt = t[p : p + H]
            cc = cc_all[p : p + H]
            y = np.where(cc, c[p : p + H], yt)
            if np.isnan(yt[~cc]).any() or np.isnan(y).any():
                drops.append((split, "target day has a missing or flagged hour"))
                continue
            kx = k[max(p - L, 0) : p]
            n_seasonal_x = int((kx == SEASONAL).sum())
            x = no_lookahead(c[p - L : p], kx) if has_history else np.full(L, np.nan)
            if np.isnan(x).any() or n_seasonal_x > spec.max_filled_input_hours:
                if not keep_without_input:
                    drops.append((split, "input too gappy"))
                    continue
                x = np.full(L, np.nan)

            rows.append(
                {
                    "building": b,
                    "issue_time": date + pd.Timedelta(hours=h0),
                    "date": date,
                    "split": split,
                    "n_interp_x": int((kx == INTERP).sum()),
                    "n_seasonal_x": n_seasonal_x,
                    "n_unscored_y": int(cc.sum()),
                }
            )
            xs.append(x)
            ys.append(y)
            yts.append(yt)

    cols = ["building", "issue_time", "date", "split", "n_interp_x", "n_seasonal_x", "n_unscored_y"]
    index = pd.DataFrame(rows, columns=cols)
    index = index.merge(days.drop(columns="split"), left_on="date", right_index=True, how="left")
    index.index.name = "window_id"
    dropped = pd.DataFrame(drops, columns=["split", "reason"]).value_counts().rename("windows").reset_index()

    def stack(parts: list, width: int) -> np.ndarray:
        return np.stack(parts) if parts else np.empty((0, width))

    return index, stack(xs, L), stack(ys, H), stack(yts, H), dropped
