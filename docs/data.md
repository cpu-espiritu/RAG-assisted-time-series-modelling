# Data

Current facts only: what the data looks like now, with the current loader config. History of how
it got this way is in `docs/decisions.md`. The loader summary below comes from
`python3 -m src.data.loader configs/data/bdg2_robin.yaml`; re-run it and update this file when the
config changes.

## Source

- **BDG-2** (Building Data Genome 2), hourly electricity.
- `data/raw/electricity.csv`: wide; one `timestamp` column plus one column per meter, named
  `Site_usage_Name` (e.g. `Robin_education_Leslie`).
- `data/raw/metadata.csv`: one row per building; gives timezone and primary space use.
- Span: 2016-01-01 00:00 to 2017-12-31 23:00 (17,544 hours).
- `data/electricity_cleaned.csv` (BDG-2's cleaned version) is used only by
  `notebooks/chronos_explore.ipynb`. The thesis pipeline reads the raw file.
- No weather file in `data/raw/` yet.

## Robin, the main site

- UCL campus, London. Timezone `Europe/London`.
- 52 electricity meters: Education 22, Office 17, Lodging/residential 10, Public services 2,
  Entertainment/public assembly 1.
- Timestamps are local wall-clock time: summer and winter weekday profiles line up with no shift
  (correlation 0.993).

## Reference sites

Used only to calibrate data-quality thresholds, never for forecasting.

| Site | Electricity meters |
|---|---|
| Bear | 92 |
| Fox | 137 |
| Rat | 305 |

## What the raw data looks like

- **Frozen (flatline) meters are the main fault.** Meters repeat one exact value for hours to
  weeks. 9.37% of kept meter-hours are flagged as flatline.
- **The longest block is in spring 2016:** several meters (e.g. `Robin_public_Cami`,
  `Robin_office_Dina`) are flat from 2016-03-08 13:00 to 2016-04-21 23:00 (1,067 hours).
- **Many single-day flatlines,** often starting around 01:00–02:00 and lasting 22–24 h
  (e.g. `Robin_office_Wai` and `Robin_lodging_Phillip` in summer 2017).
- **`Robin_education_Della` has many isolated one-hour zero readings,** most of the zero flags in
  the hand-label sample.
- BDG-2's "cleaned" file only blanks readings (NaN), so the frozen runs are there too.
- Missing hours: 0.00% of kept meter-hours. Zero readings: 0.03%. Site-wide outage hours: 0.

## Current cleaning thresholds

`configs/data/bdg2_robin.yaml` is the source of truth; values and reasons copied here.

| Setting | Value | Reason |
|---|---|---|
| `min_present_frac` | 0.9 | Keeps 51 of 52 meters; the same meters for any threshold from 51% to 99% |
| `flatline_hours` | 18 | Shortest run length with flag rate ≤ 0.1% on the clean reference sites (0.091%, 10 known stuck meters excluded) |
| `site_outage_zero_frac` | 0.35 | Never fires on Robin (max 5.9%); kept as a check, not tuned |
| `max_interp_hours` | 8 | Longest gap where a straight line beats the week-earlier copy in the back-test |
| `low_res_max_distinct` | 20 | No coarse group found; no meter is low-resolution |
| `flatline_hours_low_res` | 72 | No low-resolution meters on Robin or the reference sites; not calibrated |

"Flag rate on clean sites" is an upper bound on false flags, not a false-flag rate: some long runs
on those sites are real faults too.

## What the loader produces

- **Meters kept:** 51 of 52. `Robin_office_Erma` is dropped (50.1% of hours present).
- **Low-resolution meters:** 0.
- **Clock-change slots:** 4, kept but not scored. Clock-change days aren't dropped.
- **Day-level rule:** a target day with any missing or flagged hour is left out of memory,
  training, calibration and scoring.
- **Input fill:** 0.03% of input hours interpolated, 0.89% copied from a week earlier.
- **Training set** (`training_set()`, fixed Jan–Oct 2016): the last target ends 2016-11-01 00:00.

**Growing memory** (`src/data/memory.py`, `memory` in `configs/pilot.yaml`), cut at 2016-12-31 for the
pilot: 15,998 complete building-days from 51 buildings.

- 14,808 have a usable 168 h input, so Set A can compare them. The other 1,190 can be matched by
  calendar only; 272 of those are 1–7 Jan 2016.
- A pilot forecast sees 25 to 365 earlier days of its own building (median 186).
- Earlier closure or bank-holiday days of the same building, for each closure or bank-holiday target
  (earlier days of the same event count too):

| Event (first date) | Building-days | Fewest | Median |
|---|---|---|---|
| Easter (2016-03-25) | 138 | 2 | 5 |
| Early May (2016-05-02) | 23 | 8 | 9 |
| Spring (2016-05-30) | 43 | 2 | 10 |
| August (2016-08-29) | 24 | 4 | 11 |
| Christmas (2016-12-24) | 390 | 0 | 12 |

**Pilot windows** (`src/data/pilot.py`, `configs/pilot.yaml`): 12,622 building-days, 51 buildings,
338 days from 2016-01-29 to 2016-12-31, each with 672 h of history. 730 are unusual:

| Event (first date) | Dates | Buildings | Building-days |
|---|---|---|---|
| Easter (2016-03-25) | 7 | 23 | 161 |
| Early May (2016-05-02) | 2 | 23 | 46 |
| Spring (2016-05-30) | 2 | 43 | 85 |
| August (2016-08-29) | 2 | 24 | 48 |
| Christmas (2016-12-24) | 8 | 50 | 390 |

Windows per split (one window = one building × one target day):

| Split | Windows kept | Days | Dropped: input too gappy | Dropped: target day missing or flagged |
|---|---|---|---|---|
| memory | 11,826 | 298 | 901 | 2,471 |
| validation | 2,982 | 61 | 17 | 112 |
| calibration | 4,273 | 90 | 151 | 166 |
| test | 12,689 | 275 | 520 | 816 |
