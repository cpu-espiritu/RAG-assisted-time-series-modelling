"""Seasonal naive: tomorrow looks like the same day last week. The baseline to beat.

Point forecast: the load 168 h earlier. Spread: how wrong that rule was over the input window, for
the same hour of day. Each error is used with both signs, so the median stays the naive forecast.
"""

from __future__ import annotations

import numpy as np

WEEK, DAY = 168, 24


def seasonal_naive(X: np.ndarray, levels) -> np.ndarray:
    """X: (n, whole days of hours, at least 2 weeks), ending at the issue time -> (n, 24, levels)."""
    n, hours = X.shape
    if hours % DAY or hours < 2 * WEEK:
        raise ValueError(f"needs whole days and at least two weeks of history, got {hours} h")
    point = X[:, -WEEK : -WEEK + DAY]
    errors = (X[:, WEEK:] - X[:, :-WEEK]).reshape(n, -1, DAY)
    errors = np.concatenate([errors, -errors], axis=1)
    return point[..., None] + np.moveaxis(np.quantile(errors, levels, axis=1), 0, -1)
