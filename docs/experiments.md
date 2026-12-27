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
| T2 | Seasonal naive vs Chronos-2 (168/672 h, calendar on/off) | Best version's error is 25%+ higher on unusual days | Focus on trust and flagging | done | **No go.** Best version (672 h, no calendar): median unusual/ordinary CRPS ratio 1.20 (95% CI 1.06–1.57), under 1.25. It leads 672 h + calendar by only 3.181 vs 3.195 kWh, and that version's ratio is 1.01. By event: Christmas 1.01 (more than half the unusual building-days), the other four 1.45–2.25; with calendar 0.88 and 1.14–1.40. Only 5 events (`results/pilot_t2/`) | `bb99df5` |
| T2a | Where are each building's worst 10% of days? (follow-up) | Descriptive, no pass mark | | done | 672 h without / with calendar: 194 / 122 of 1,281 worst days are calendar events (15% / 10%, against 5.8% of all days) and 1,087 / 1,159 are ordinary. 48% / 31% of first days off are among the worst (chance 10%). Shared ordinary dates: 18–21 Jul, 13 and 16 Sep, 23 Dec (cause not checked) | `1ffa617` |
| T2b | Does Chronos-2's range predict its own error? (follow-up) | Descriptive, no pass mark | | done | Partly. Rank correlation of 80% width with MAE within a building: 0.52 / 0.53 without / with calendar, 0.45 on ordinary workdays alone, positive in every building over all days. Widest fifth of days has 1.48x / 1.43x average error, narrowest 0.67x / 0.69x. On unusual days without calendar the width grows 1.07x and the error 1.19x; with calendar 1.24x and 1.00x | `1ffa617` |
| T2c | Which part of a closure is hardest? (follow-up) | Descriptive, no pass mark | | done | CRPS against ordinary days, without / with calendar: first day off 1.88 / 1.18 (5 events), middle days 1.06 / 0.91 (2 events), first day back 1.43 / 1.12 (4 events; Christmas's is in 2017). Christmas's first day off was a Saturday (0.85 / 0.84); the other four were weekdays (2.05–3.15 / 1.23–2.23) | `1ffa617` |
| T2d | Error as a share of load (follow-up) | Descriptive, no pass mark | | done | Total error / total load, ordinary / unusual: 5.0% / 7.0% without calendar, 5.1% / 6.3% with. Median ratio within a building 1.53 (95% CI 1.26–1.79) and 1.15 (1.06–1.29). Higher than in kWh because unusual days use about 16% less | `1ffa617` |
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

After the pilot, every method, ours included, gets the same split conformal. Pilot rows are raw,
uncalibrated intervals on 2016 days: ordinary / unusual days, in kWh, median across buildings
(12,622 building-days, 51 buildings; 730 unusual building-days from 5 events).

| ID | Method | Status | CRPS | Cov 90% (width) | MAE | Commit |
|---|---|---|---|---|---|---|
| B1 | Seasonal naive (same hour last week) (pilot) | done, uncalibrated | 5.51 / 12.40 | 85% / 71% (30.1 / 40.2) | 7.00 / 15.59 | `bb99df5` |
| B2a | Chronos-2, 168 h (pilot) | done, uncalibrated | 3.73 / 4.78 | 87% / 83% (21.1 / 20.5) | 4.88 / 5.96 | `bb99df5` |
| B2b | Chronos-2, 168 h + calendar (pilot) | done, uncalibrated | 3.67 / 3.52 | 86% / 86% (19.6 / 19.7) | 4.76 / 4.36 | `bb99df5` |
| B2c | Chronos-2, 672 h (pilot) | done, uncalibrated | 3.02 / 5.27 | 88% / 80% (16.5 / 16.9) | 3.99 / 6.67 | `bb99df5` |
| B2d | Chronos-2, 672 h + calendar (pilot) | done, uncalibrated | 3.09 / 3.36 | 86% / 89% (15.6 / 21.7) | 4.09 / 4.36 | `bb99df5` |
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
