"""Scores for 24 h quantile forecasts: one row per building-day. Every method is scored here.

y: (n, 24) real readings, NaN only in a clock-change slot, which no score counts.
q: (n, 24, len(levels)) forecast quantiles in kWh, in increasing order.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

INTERVALS = (50, 80, 90)


def pinball(y: np.ndarray, q: np.ndarray, levels: np.ndarray) -> np.ndarray:
    """Quantile loss per hour and level: being on the wrong side of a high quantile costs more."""
    miss = y[..., None] - q
    return np.maximum(levels * miss, (levels - 1) * miss)


def crps(y: np.ndarray, q: np.ndarray, levels: np.ndarray) -> np.ndarray:
    """CRPS per hour, approximated as twice the mean pinball loss over evenly spaced levels.

    In kWh, like MAE, but it scores the whole range: too wide and too narrow both cost."""
    return 2 * pinball(y, q, levels).mean(axis=-1)


def _level(levels: np.ndarray, p: float) -> int:
    hit = np.flatnonzero(np.isclose(levels, p))
    if len(hit) != 1:
        raise ValueError(f"quantile level {p} is needed for scoring but isn't in the config")
    return int(hit[0])


def score_days(y: np.ndarray, q: np.ndarray, levels) -> pd.DataFrame:
    """Every daily score. Coverage is the share of the day's hours inside the interval."""
    levels = np.asarray(levels, dtype=float)
    if q.shape != (*y.shape, len(levels)):
        raise ValueError(f"forecast shape {q.shape} doesn't match truth {y.shape} x {len(levels)} levels")
    if np.isnan(q).any():
        raise ValueError("forecast contains NaN")
    scored = ~np.isnan(y)

    def day_mean(per_hour: np.ndarray) -> np.ndarray:
        return np.where(scored, per_hour, 0.0).sum(axis=1) / scored.sum(axis=1)

    err = y - q[..., _level(levels, 0.5)]
    out = {
        "n_hours": scored.sum(axis=1),
        "mean_load": day_mean(y),
        "mae": day_mean(np.abs(err)),
        "sq_err": day_mean(err**2),
        "crps": day_mean(crps(y, q, levels)),
    }
    for pct in INTERVALS:
        alpha = 1 - pct / 100
        lo, hi = q[..., _level(levels, alpha / 2)], q[..., _level(levels, 1 - alpha / 2)]
        outside = np.maximum(lo - y, 0) + np.maximum(y - hi, 0)
        out[f"cov{pct}"] = day_mean((y >= lo) & (y <= hi))
        out[f"width{pct}"] = day_mean(hi - lo)
        out[f"winkler{pct}"] = day_mean((hi - lo) + 2 / alpha * outside)
    return pd.DataFrame(out)


def pit_counts(y: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Hours falling between each pair of neighbouring quantiles (len(levels) + 1 bins).

    If the ranges are honest every bin gets the same share. A U shape means too narrow."""
    rank = (q < y[..., None]).sum(axis=-1)[~np.isnan(y)]
    return np.bincount(rank, minlength=q.shape[-1] + 1)
