# Architecture

The target design, with the status of each part. Update a part's status when it changes.

Status key: **built** (in `src/`, tested) · **in progress** · **planned** · **stretch**.

## Pipeline

Green = built, grey = planned, dashed = stretch.

```mermaid
flowchart LR
  RAW[Raw meters<br/>BDG-2] --> LOAD[Data loader]
  CALT[Calendar tags] --> LOAD
  LOAD --> MB[Memory bank]
  LOAD --> IN[Input windows]
  LOAD --> CS[Calibration set]
  LOAD --> GT[Ground truth]
  MB & IN --> SA[Set A<br/>load similarity]
  MB & CALT --> SB[Set B<br/>calendar]
  SA & SB --> ENS[Analog ensemble]
  SA & SB --> CF[Conflict<br/>gap, spread]
  IN & CALT --> CH[Chronos-2 backbone]
  ENS & CH & CF --> BL[Conflict rule + blend]
  BL & CS --> CP[Conformal calibration]
  CP & CF --> OUT[Forecast + flag]
  OUT & GT --> EV[Evaluation]
  OUT -.stretch.-> LLM[LLM triage agent]

  classDef built fill:#d4edda,stroke:#2e7d32
  classDef planned fill:#eeeeee,stroke:#9e9e9e
  classDef stretch fill:#ffffff,stroke:#9e9e9e,stroke-dasharray:4 3
  class RAW,LOAD,CALT,MB,IN,CS,GT,CH,EV built
  class SA,SB,ENS,CF,BL,CP,OUT planned
  class LLM stretch
```

## Stages

Each stage: input → output, the one thing that must hold true, and its status.

| Stage                                               | Input → output                                                                                                                                                          | Must hold true                                                                                                                                                                                             | Status                                                                                                                                          |
| --------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| **Data loader** (`src/data/loader.py`)              | Raw meters + metadata + configs → `Dataset` with `training_set()`, `inputs(split)`, `calibration_set()`, `ground_truth(split)`                                           | Ground truth is real readings (NaN where missing or flagged), never filled. Input windows never use a value from after the issue time (`windowing.no_lookahead`)                                           | **built**: tested on synthetic data; runs on raw Robin. Pilot mode **built** (`src/data/pilot.py`) |
| **Growing memory** (`src/data/memory.py`) | Hourly tables + calendar tags → `GrowingMemory.at(issue_time)`: every complete day so far, all buildings, with the hours before it (Set A) and its tags (Set B) | A day is visible only once its 24 h ended by the issue time, own and borrowed days alike. For looking days up only; fitted weights use `training_set()` (Jan–Oct 2016) | **built**: cut-off tested on synthetic data; built on raw Robin for the pilot. No method uses it yet |
| **Calendar tags** (`src/data/calendar_features.py`) | Dates + `configs/calendars/robin.yaml` → weekday, bank holiday, closure, term tags                                                                                      | Only uses things known in advance (calendar, not load)                                                                                                                                                     | **built**; closures checked against UCL notices except Easter 2017; 2016-17 terms are estimates (TEMP, see below)                               |
| **Baselines** (`src/models/`)                       | Input windows → 24 h quantiles                                                                                                                                          | Same loader windows as every other method; after the pilot, each one wrapped in split conformal                                                                                                            | Seasonal naive **built** (`seasonal_naive.py`); the rest **planned**                                                                            |
| **Chronos-2 backbone** (`src/models/chronos2.py`)   | 168 or 672 h input window + one working/non-working series for the history and target day → 24 h quantiles                                                              | Sees only the input window and tags known in advance; normalisation uses the input window only; windows in a batch can't see each other                                                                    | **built**, all four pilot versions scored (T2)                                                                                                  |
| **Set A / Set B retrieval** (`src/retrieval/`)      | Memory + today's input (A) or tomorrow's tags (B) → k neighbour days each, from the building's own days or borrowed from related buildings, with the 24 h that followed | Memory grows daily in every split: a day can be a neighbour once its 24 h ended before the issue time, own and borrowed days alike. An earlier test day can be looked up, never fitted, tuned or chosen on | **planned**                                                                                                                                     |
| **Analog ensemble + conflict** (`src/retrieval/`)   | Neighbours → ensemble quantiles per set; conflict = the A–B gap and the spread within each set, kept as separate outputs                                                | Computed from neighbours only, nothing from the target day                                                                                                                                                 | **planned**                                                                                                                                     |
| **Conflict rule + blend** (`src/models/`)           | Set A and Set B ensembles + Chronos-2 quantiles + gap and spread → average, choose or widen, then blend → quantiles                                                     | The pilot tunes nothing; after the pilot, any weights or settings are tuned on the validation slice only                                                                                                   | **planned**                                                                                                                                     |
| **Conformal calibration** (`src/calibration/`)      | Blended quantiles + calibration set → calibrated intervals (split and grouped conformal)                                                                                | Uses the calibration slice only                                                                                                                                                                            | **planned**                                                                                                                                     |
| **Flag** (extension)                                | Gap and spread → flag per forecast                                                                                                                                      | Threshold fixed before the test split is touched                                                                                                                                                           | **planned**                                                                                                                                     |
| **Evaluation** (`src/eval/`)                        | Forecasts + ground truth → `results/` (one CSV row per method × building × day), metrics, stats, plots                                                                  | Scored against raw ground truth; all tables and plots generated from `results/`                                                                                                                            | **built** for the pilot; risk–coverage and landing position **planned**                                                                         |
| **Runner** (`src/run.py`)                           | Config → results rows, tables and plots                                                                                                                                 | Every method goes through the same path                                                                                                                                                                    | **built** for the pilot; seeds and ablation switches **planned**                                                                                |
| **LLM triage agent**                                | Flagged forecasts → plain-language explanation                                                                                                                          | Not started until the core is done                                                                                                                                                                         | **stretch**                                                                                                                                     |

## Code layout

| Path               | Holds                                                                            | Status                         |
| ------------------ | -------------------------------------------------------------------------------- | ------------------------------ |
| `src/data/`        | loader, growing memory, pilot, calendar features, splits, windowing, `config_io` | built                          |
| `src/models/`      | baselines, backbone, conflict rule + blend                                       | partly built                   |
| `src/retrieval/`   | Set A, Set B, borrowed days, analog ensemble, conflict                           | planned                        |
| `src/calibration/` | split and grouped conformal                                                      | planned                        |
| `src/eval/`        | metrics, summaries and stats, plots, risk–coverage                               | partly built                   |
| `src/run.py`       | config-driven runner                                                             | built for the pilot            |
| `configs/`         | splits, data, calendars, QC labels; later methods, k, ablations, seeds           | partly built                   |
| `tests/`           | leakage and unit tests                                                           | built for the loader, memory and pilot |
| `notebooks/`       | exploration and threshold checks only                                            | in use                         |
| `results/`         | summary tables and plots (committed); per-day scores and forecasts (git-ignored) | in use                         |
| `data/`            | raw BDG-2 files and the loader cache (git-ignored)                               | in use                         |

## Design rationale

TODO: FYP arguements

- **Why analogs + backbone, not either alone:** what each one gets wrong on its own.
- **Why two retrieval sets:** what load similarity sees that the calendar doesn't, and the reverse.
- **Why conflict between the sets:** why the A–B gap, compared with the spread within each set,
  should track error.
- **Why conformal after the blend:** what calibration guarantees and what it doesn't.

## Temporary and open items

Every `TEMP:` marker in the repo is listed here. Remove the entry when the marker goes.

**TEMP markers**

- `configs/calendars/robin.yaml`: most dates are now checked against UCL notices (marked
  `CONFIRMED`). Two are still unchecked, and both need fixing before the Set B work:
  - 2016-17 term dates (`ESTIMATE`, from UCL's usual pattern).
  - Easter 2017 closure (`INCOMPLETE`: only the bank-holiday weekend, 14-17 Apr). This falls in
    the **test split**, so any real closure days beyond it are tagged as workdays there.

**Open items** (from the threshold-checks commit, `e8cddfd`)

- `weather.csv` isn't in `data/raw/`, so the heatwave check ran on the hand-listed heatwaves only
  (`checks.heatwave_threshold_c` is still `null`).
- The 50 hand labels in `configs/qc/flag_labels.yaml` aren't filled in, so each check's precision is
  unknown.
- The resolution check doesn't catch `Robin_education_Della`, which looks like a coarse meter.
- The threshold-checks figures haven't been analysed yet.
