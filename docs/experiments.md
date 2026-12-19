# Experiments

The plan, with results filled in as runs finish. Commit messages stay the full record
(`/log-experiment`); this file is the overview.

When a run finishes: set its status, write the headline result **from `results/` or the notebook
output, never from memory**, and add the commit hash.

Unless a row says otherwise: target days from the test split, CRPS as the main metric, median
across buildings with bootstrap CIs, paired Wilcoxon between methods, at least 3 seeds for neural
models. Metric definitions: `.claude/rules/metrics.md`.

Status: **done** · **running** · **planned**.

## Data and exploration

| ID | Question | Setup | Status | Result | Commit |
|---|---|---|---|---|---|
| D1 | What does Robin's load look like, and is the cleaned file usable? | `notebooks/chronos_explore.ipynb`: cleaned file, frozen-meter mask, ACF, MSTL (24, 168), seasonal-naive rolling-origin backtest over 2017 | done | Cleaned file has long frozen runs (see `docs/data.md`); backtest scores are in the notebook | `22eb657` |
| D2 | Which cleaning thresholds hold up on raw data? | `notebooks/threshold_checks.ipynb` on raw BDG-2, reference sites Bear/Fox/Rat | done (figures not analysed) | Values written to `configs/data/bdg2_robin.yaml` with reasons | `e8cddfd` |
| D3 | How precise is each data-quality check? | Hand-label the 50 flags in `configs/qc/flag_labels.yaml`, re-run section 9 | planned | Precision per check with 95% Wilson interval | |

## Baselines

Each one wrapped in split conformal.

| ID | Method | Status | CRPS | Cov 90% (width) | MAE | Commit |
|---|---|---|---|---|---|---|
| B1 | Seasonal naive (same hour last week) | planned | | | | |
| B2 | 7-day average with spread | planned | | | | |
| B3 | Chronos-2 zero-shot | planned | | | | |
| B4 | DLinear (Time-Series-Library) | planned | | | | |
| B5 | RAFT (public code) | planned | | | | |

## Proposed model and research questions

| ID | Question | Setup | Status | Result | Commit |
|---|---|---|---|---|---|
| P1 | Full model | Set A + Set B → analog ensemble + trust → blend with Chronos-2 → conformal → flag | planned | | |
| RQ1 | Does neighbour disagreement predict error beyond the backbone and time of day? | Spread–error correlation within hour-of-week slots, controlling for backbone uncertainty | planned | | |
| RQ2 | Does the trust-weighted blend beat conformal alone and RAFT on uncertainty? | P1 vs B3 + conformal vs B5: CRPS, coverage and width at 50/80/90%, Winkler | planned | | |
| RQ3 | Where does it help most? | P1 vs B3 broken down by day type, building type, history length | planned | | |
| RQ4 | Can the trust signal flag untrustworthy forecasts? | Risk–coverage curve vs random skipping | planned | | |

## Ablations

Each one is a config switch on P1 (`.claude/rules/ablations.md`).

| ID | Change | Status | Result | Commit |
|---|---|---|---|---|
| A1 | Random neighbours instead of retrieved | planned | | |
| A2 | Set A only | planned | | |
| A3 | Set B only | planned | | |
| A4 | Fixed blend weight (ignore trust) | planned | | |
| A5 | No calibration | planned | | |
| A6 | k = 5 / 10 / 20 | planned | | |
| A7 | Calendar filtering off | planned | | |

## Other runs

| ID | Question | Setup | Status | Result | Commit |
|---|---|---|---|---|---|
| U1 | Upper bound with actual future weather | **Upper bound only, clearly labelled; never in main results** | planned | | |
| E1 | Efficiency | Inference time and memory per method | planned | | |
