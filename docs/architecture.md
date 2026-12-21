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
  SA & SB --> TR[Trust signal]
  IN --> CH[Chronos-2 backbone]
  ENS & CH & TR --> BL[Trust-weighted blend]
  BL & CS --> CP[Conformal calibration]
  CP & TR --> OUT[Forecast + flag]
  OUT & GT --> EV[Evaluation]
  OUT -.stretch.-> LLM[LLM triage agent]

  classDef built fill:#d4edda,stroke:#2e7d32
  classDef planned fill:#eeeeee,stroke:#9e9e9e
  classDef stretch fill:#ffffff,stroke:#9e9e9e,stroke-dasharray:4 3
  class RAW,LOAD,CALT,MB,IN,CS,GT built
  class SA,SB,ENS,TR,CH,BL,CP,OUT,EV planned
  class LLM stretch
```

## Stages

Each stage: input → output, the one thing that must hold true, and its status.

| Stage                                                 | Input → output                                                                                                                | Must hold true                                                                                                                                                   | Status                                                                                                                           |
| ----------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| **Data loader** (`src/data/loader.py`)                | Raw meters + metadata + configs → `Dataset` with `memory_bank()`, `inputs(split)`, `calibration_set()`, `ground_truth(split)` | Ground truth is real readings (NaN where missing or flagged), never filled. Input windows never use a value from after the issue time (`windowing.no_lookahead`) | **built**: 45 tests pass on synthetic data; runs on raw Robin                                                                    |
| **Calendar tags** (`src/data/calendar_features.py`)   | Dates + `configs/calendars/robin.yaml` → weekday, bank holiday, closure, term tags                                            | Only uses things known in advance (calendar, not load)                                                                                                           | **built**; closures checked against UCL notices except Easter 2017; 2016-17 terms are estimates (TEMP, see below)                |
| **Baselines** (`src/models/`)                         | Input windows → 24 h quantiles                                                                                                | Same loader windows as every other method; each one wrapped in split conformal                                                                                   | **planned**. Seasonal naive exists only in `notebooks/chronos_explore.ipynb` (exploration version: point forecast, cleaned file) |
| **Chronos-2 backbone** (`src/models/`)                | 168 h input window → 24 h quantiles                                                                                           | Sees only the input window; normalisation uses the input window only                                                                                             | **planned** (`chronos-forecasting` 2.3.2 installed)                                                                              |
| **Set A / Set B retrieval** (`src/retrieval/`)        | Memory bank + today's input (A) or tomorrow's tags (B) → k neighbour days each, with the 24 h that followed                   | Every neighbour's future ends before the issue time (memory bank's last future ends 2016-11-01 00:00)                                                            | **planned**                                                                                                                      |
| **Analog ensemble + trust signal** (`src/retrieval/`) | Neighbours → ensemble quantiles; trust = A-vs-B disagreement + within-set spread                                              | Computed from neighbours only, nothing from the target day                                                                                                       | **planned**                                                                                                                      |
| **Blend** (`src/models/`)                             | Ensemble + Chronos-2 quantiles + trust → blended quantiles                                                                    | Any weights or settings are tuned on the validation slice only                                                                                                   | **planned**                                                                                                                      |
| **Conformal calibration** (`src/calibration/`)        | Blended quantiles + calibration set → calibrated intervals (split and grouped conformal)                                      | Uses the calibration slice only                                                                                                                                  | **planned**                                                                                                                      |
| **Flag**                                              | Trust signal → low-trust flag per forecast                                                                                    | Threshold fixed before the test split is touched                                                                                                                 | **planned**                                                                                                                      |
| **Evaluation** (`src/eval/`)                          | Forecasts + ground truth → `results/` (one CSV row per method × building × day), metrics, stats, risk–coverage                | Scored against raw ground truth; all tables and plots generated from `results/`                                                                                  | **planned**                                                                                                                      |
| **Runner** (`src/run.py`)                             | Config (method × dataset × seed, ablation switches) → results rows                                                            | Every method goes through the same path                                                                                                                          | **planned**                                                                                                                      |
| **LLM triage agent**                                  | Flagged forecasts → plain-language explanation                                                                                | Not started until the core is done                                                                                                                               | **stretch**                                                                                                                      |

## Code layout

| Path               | Holds                                                                  | Status                |
| ------------------ | ---------------------------------------------------------------------- | --------------------- |
| `src/data/`        | loader, calendar features, splits, windowing, `config_io`              | built                 |
| `src/models/`      | baselines, backbone, blend                                             | planned               |
| `src/retrieval/`   | Set A, Set B, analog ensemble, trust signal                            | planned               |
| `src/calibration/` | split and grouped conformal                                            | planned               |
| `src/eval/`        | metrics, stats, risk–coverage                                          | planned               |
| `src/run.py`       | config-driven runner                                                   | planned               |
| `configs/`         | splits, data, calendars, QC labels; later methods, k, ablations, seeds | partly built          |
| `tests/`           | leakage and unit tests                                                 | built for `src/data/` |
| `notebooks/`       | exploration and threshold checks only                                  | in use                |
| `results/`         | one CSV row per method × building × day                                | not created yet       |
| `data/`            | raw BDG-2 files and the loader cache (git-ignored)                     | in use                |

## Design rationale

TODO: FYP arguements

- **Why analogs + backbone, not either alone:** what each one gets wrong on its own.
- **Why two retrieval sets:** what load similarity sees that the calendar doesn't, and the reverse.
- **Why disagreement as a trust signal:** why A-vs-B disagreement should track error.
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
