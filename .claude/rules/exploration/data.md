---
paths:
  - "notebooks/chronos_explore.ipynb"
---

> Exploration notebook only: it uses `electricity_cleaned.csv` and point forecasts.
> The thesis pipeline in `src/` follows `leakage.md`, `docs/data.md`, `task-and-splits.md` and `metrics.md`.

# Data rules

## The file
- `data/electricity_cleaned.csv`: wide, hourly, one `timestamp` column plus one column per meter,
  named `Site_usage_Name` (e.g. `Robin_education_Leslie`). Years 2016–2017.
- 175 MB: never `Read`/`cat`/`head` it into context. Use pandas: `nrows=` to peek,
  `usecols=` to load only the needed meters. Columns: `pd.read_csv(path, nrows=0).columns`.
- `data/` is read-only. Write anything derived to `outputs/`.

## Selecting a site
- Use `filter(regex=r"^Robin_")`, never `filter(like="Robin")`: building names can match
  another site's prefix (`Lamb_education_Robin` is a Lamb meter).
- Reindex to a regular grid with `.set_index("timestamp").asfreq("h")` before any analysis.
- Site total = sum over meters with no missing hours (`dropna(axis=1)`); state how many of
  how many meters were kept.

## "Cleaned" does not mean clean
- Many meters repeat one exact value for days or weeks: stuck meters, not real load. BDG-2's
  cleaning only blanks readings (NaN), so these runs come from the raw data.
- A meter is **frozen** while it repeats the same value for `MIN_HOURS = 12`+ hours.
  For a site total, an hour is **faulty** when `MIN_METERS = 10`+ meters are frozen;
  for a single building, when that meter is frozen.
- Also faulty: 2016-01-01 00:00, 2017-01-01 00:00 (year start) and 2016-10-30 01:00,
  2017-03-26 02:00, 2017-10-29 01:00 (clock changes).
- Two series come out of masking, and they must not be swapped:
  - `y_true`: raw with faulty hours set to NaN. Used for **scoring** and for statistics.
  - `y`: `y_true` filled by same hour-of-week (ffill, then bfill). Gap-free **model input** only.
- If masking parameters change, re-run `/data-check` and say how the masked share moved.
