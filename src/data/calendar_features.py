"""Day tags (weekday, bank holiday, term, ...) shared by every method. Set B matches on these.

Named calendar_features rather than calendar so it can never shadow Python's own `calendar` module.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import yaml


def load_calendar(path: str | Path) -> dict:
    return yaml.safe_load(Path(path).read_text()) or {}


def tag_days(dates: pd.DatetimeIndex, calendar: dict, tz: str) -> pd.DataFrame:
    """One row per local date with the tags every method sees.

    day_type: "holiday" (bank holiday or closure) > "weekend" > "workday".
    term: the term name from the calendar config, otherwise "vacation".
    is_dst_change: the local day has 23 or 25 hours (clocks change).
    is_nonworking: weekend, bank holiday or closure.
    is_first_day_back: first workday after a bank holiday or closure (weekends in between are skipped).
    is_unusual: bank holiday, closure or first day back. Decided by the calendar, never by the load.
    event_id: first date of the unusual event a day belongs to, "" on ordinary days. A holiday, its
        closure and the day back are one event, because they aren't independent evidence.
    """
    dates = pd.DatetimeIndex(dates).normalize()
    out = pd.DataFrame(index=dates)
    out.index.name = "date"

    out["dow"] = dates.dayofweek
    out["is_weekend"] = dates.dayofweek >= 5

    bank = pd.to_datetime(calendar.get("bank_holidays") or [])
    out["is_bank_holiday"] = dates.isin(bank)

    closure = np.zeros(len(dates), dtype=bool)
    for c in calendar.get("closures") or []:
        closure |= (dates >= pd.Timestamp(c["start"])) & (dates <= pd.Timestamp(c["end"]))
    out["is_closure"] = closure

    term = np.full(len(dates), "vacation", dtype=object)
    for t in calendar.get("terms") or []:
        inside = (dates >= pd.Timestamp(t["start"])) & (dates <= pd.Timestamp(t["end"]))
        if (term[inside] != "vacation").any():
            raise ValueError(f"term {t} overlaps another term")
        term[inside] = t["name"]
    out["term"] = term

    out["day_type"] = np.select(
        [out["is_bank_holiday"] | out["is_closure"], out["is_weekend"]], ["holiday", "weekend"], "workday"
    ).astype(object)

    out["is_nonworking"] = out["day_type"] != "workday"
    out["is_first_day_back"], out["event_id"] = _unusual_events(out["day_type"])
    out["is_unusual"] = out["event_id"] != ""

    # Length of each local day: midnight to next midnight, in real hours.
    start = dates.tz_localize(tz)
    end = (dates + pd.Timedelta(days=1)).tz_localize(tz)
    out["is_dst_change"] = (end - start) != pd.Timedelta(hours=24)
    return out


def _unusual_events(day_type: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    """Walk through the days in order: a holiday opens an event, the next workday closes it."""
    back = np.zeros(len(day_type), dtype=bool)
    event = np.full(len(day_type), "", dtype=object)
    current = ""
    for i, (date, kind) in enumerate(day_type.items()):
        if kind == "holiday":
            current = current or str(date.date())
            event[i] = current
        elif kind == "workday" and current:
            back[i], event[i], current = True, current, ""
    return back, event
