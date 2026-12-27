"""Chronos-2: a pretrained time-series model, used as is (nothing is fitted here).

Settings (configs/pilot.yaml): history 168 or 672 h, calendar input on/off, model revision.

Calendar input: one 0/1 series, `is_nonworking` (weekend, bank holiday or closure), for the history
and the target day. A separate "holiday" tag would not work: Chronos-2 learns what a tag means from
the history it is given, and a holiday usually has no earlier holiday in the last 1-4 weeks. Weekends
are always there, so a holiday can be read as "like a weekend".
"""

from __future__ import annotations

import numpy as np
import pandas as pd

DAY = 24


def load_pipeline(cfg: dict):
    import torch  # imported here so the tests and CI don't need PyTorch
    from chronos import Chronos2Pipeline

    device = cfg["device"]
    if device == "auto":
        device = "mps" if torch.backends.mps.is_available() else "cpu"
    return Chronos2Pipeline.from_pretrained(cfg["model_id"], revision=cfg["revision"], device_map=device)


def make_inputs(X: np.ndarray, issue_time: pd.Series, nonworking: pd.Series | None) -> list[dict]:
    """One dict per window. nonworking: 0/1 per date, or None for no calendar input."""
    windows = [{"target": x.astype(np.float32)} for x in X]
    if nonworking is None:
        return windows
    n_days = X.shape[1] // DAY
    flags = nonworking.astype(np.float32)
    for w, t in zip(windows, issue_time):
        dates = pd.date_range(t.normalize() - pd.Timedelta(days=n_days), periods=n_days + 1, freq="D")
        hourly = np.repeat(flags.loc[dates].to_numpy(), DAY)
        past, future = hourly[:-DAY], hourly[-DAY:]
        if past.min() == past.max() != future[0]:
            raise ValueError(f"calendar input is constant in the history but changes on {t}: Chronos-2 can't scale it")
        w["past_covariates"] = {"is_nonworking": past}
        w["future_covariates"] = {"is_nonworking": future}
    return windows


def chronos2(pipeline, X, issue_time, levels, *, history_hours: int, nonworking=None, batch_size: int = 256):
    """(n, history) -> (n, 24, levels). X may be longer than history_hours; only its end is used."""
    if history_hours > X.shape[1] or history_hours % DAY:
        raise ValueError(f"history_hours {history_hours} doesn't fit a {X.shape[1]} h input")
    quantiles, _ = pipeline.predict_quantiles(
        make_inputs(X[:, -history_hours:], issue_time, nonworking),
        prediction_length=DAY,
        quantile_levels=list(levels),
        batch_size=batch_size,
        cross_learning=False,  # windows in a batch must not see each other: some are later dates
    )
    return np.stack([np.asarray(q)[0] for q in quantiles])
