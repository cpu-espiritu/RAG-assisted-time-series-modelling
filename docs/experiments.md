# Experiments

The plan, with results filled in as runs finish. Commit messages stay the full record
(`/log-experiment`); this file is the overview.

When a run finishes: set its status, write the headline result **from `results/` or the notebook
output, never from memory**, and add the commit hash.

Unless a row says otherwise: pilot rows use 2016 target days only (`.claude/rules/task-and-splits.md`),
other rows use the test split; CRPS as the main metric, every score reported separately for
unusual and ordinary days with the number of separate events, median across buildings with
bootstrap CIs, paired Wilcoxon between methods, at least 3 seeds for neural models. Metric
definitions: `.claude/rules/metrics.md`.

Status: **done** · **running** · **planned**.

## Data and exploration

| ID | Question | Setup | Status | Result | Commit |
|---|---|---|---|---|---|
| D1 | What does Robin's load look like, and is the cleaned file usable? | `notebooks/chronos_explore.ipynb`: cleaned file, frozen-meter mask, ACF, MSTL (24, 168), seasonal-naive rolling-origin backtest over 2017 | done | Cleaned file has long frozen runs (see `docs/data.md`); backtest scores are in the notebook | `22eb657` |
| D2 | Which cleaning thresholds hold up on raw data? | `notebooks/threshold_checks.ipynb` on raw BDG-2, reference sites Bear/Fox/Rat | done (figures not analysed) | Values written to `configs/data/bdg2_robin.yaml` with reasons | `e8cddfd` |
| D3 | How precise is each data-quality check? | Hand-label the 50 flags in `configs/qc/flag_labels.yaml`, re-run section 9 | planned | Precision per check with 95% Wilson interval | |

## Pilot (decides the direction)

| ID | Test | Go if | Otherwise | Status | Result | Commit |
|---|---|---|---|---|---|---|
| T1 | Count unusual events | 10+ separate events, most with 3+ similar days | Add a site with different holidays, or borrow days | running | So far, from `configs/calendars/robin.yaml`: 21 dates in 2016 with 28 days of history before them, but only 5 events (Easter, early May, spring, August, Christmas). Days lost to faults are not counted yet | |
| T2 | Seasonal naive vs Chronos-2 (168/672 h, calendar on/off) | Best version's error is 25%+ higher on unusual days | Focus on trust and flagging | planned | | |
| T3 | Add Set A, Set B, both, one combined set (50/50 blend) | Beats the best Chronos-2 and random days in two-thirds of buildings | Ask why retrieval adds nothing | planned | | |
| T4 | Ceiling check | Gain is at least twice that from random days | Drop the conflict rule | planned | | |
| T5 | Conflict vs error within hour of week | Error in the top fifth of gaps is 1.5x the bottom fifth, and shuffled tags don't show it | Drop conflict as a trust signal | planned | | |
| T6 | Where the truth lands | 60%+ of conflict days within 0.2 of either end | Average them, or flag if both are wrong | planned | | |

What the outcome means for the direction:

- T4–T6 pass → conflict rule.
- Only T5 → trust signal and flag.
- Only T3 → when and why retrieval helps.
- T3 and T5 fail → is retrieval just replacing missing information?

## Baselines

Every method, ours included, gets the same split conformal.

| ID | Method | Status | CRPS | Cov 90% (width) | MAE | Commit |
|---|---|---|---|---|---|---|
| B1 | Seasonal naive (same hour last week) (pilot) | planned | | | | |
| B2 | Chronos-2, 168/672 h history, calendar input on/off (pilot) | planned | | | | |
| B3 | One combined set: same day type, then nearest load shape (pilot) | planned | | | | |
| B4 | Plain 50/50 blend, not tuned (pilot) | planned | | | | |
| B5 | Fixed blend tuned on validation; main rival for RQ2 (after the pilot) | planned | | | | |
| B6 | 7-day average with spread (after the pilot) | planned | | | | |
| B7 | DLinear (Time-Series-Library) (after the pilot) | planned | | | | |
| B8 | RAFT (public code), same growing memory (after the pilot) | planned | | | | |

## Proposed model and research questions

Research questions are provisional until the pilot is done. Reported for every RQ: day type,
building type, history length.

| ID | Question | Setup | Status | Result | Commit |
|---|---|---|---|---|---|
| P1 | Full model | Set A + Set B → A–B gap and within-set spread → conflict rule + blend with Chronos-2 → conformal → flag | planned | | |
| RQ1 | Understand: when Sets A and B conflict, does that predict error beyond Chronos-2's own uncertainty and time of day? Is the true load between them, near one, or outside both? | Error against the A–B gap within hour-of-week slots, at similar Chronos-2 interval width; landing position (0 = Set A, 1 = Set B, outside 0–1 = both wrong) | planned | | |
| RQ2 | Improve: does using conflict to average, choose or widen beat a calendar-informed Chronos-2 and a tuned fixed blend on unusual days? | P1 vs B2 (Chronos-2, calendar on) vs B5 (fixed blend tuned on validation): CRPS, coverage and width at 50/80/90%, Winkler; ceiling check against random days | planned | | |
| RQ3 | Borrow (supporting): when a building has few similar days, does retrieving from related buildings help? | P1 with own days only vs own + borrowed days, same k, for buildings with few similar days | planned | | |
| RQ4 | Flag (extension): does conflict spot untrustworthy forecasts better than Chronos-2's interval width? | Risk–coverage against random skipping and Chronos-2 interval width | planned | | |

## Ablations

Each one is a config switch on P1 (`.claude/rules/ablations.md`).

| ID | Change | Status | Result | Commit |
|---|---|---|---|---|
| A1 | Random neighbours instead of retrieved | planned | | |
| A2 | Set A only | planned | | |
| A3 | Set B only | planned | | |
| A4 | One combined set | planned | | |
| A5 | Shuffled calendar tags | planned | | |
| A6 | Fixed blend weight (ignore conflict) | planned | | |
| A7 | No calibration | planned | | |
| A8 | k = 5 / 10 / 20 | planned | | |
| A9 | History 168 / 672 h | planned | | |
| A10 | Chronos-2 calendar input on/off | planned | | |
| A11 | Own days only / own + borrowed days | planned | | |
| A12 | Fixed Jan–Oct 2016 memory / growing memory | planned | | |

## Other runs

| ID | Question | Setup | Status | Result | Commit |
|---|---|---|---|---|---|
| U1 | Upper bound with actual future weather | **Upper bound only, clearly labelled; never in main results** | planned | | |
| E1 | Efficiency | Inference time and memory per method | planned | | |
