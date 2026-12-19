# Project

Long-term goals and research questions. Must-follow rules (leakage, splits, metrics) live in
`.claude/rules/`; this file says what the project is for.

## Goal

Probabilistic day-ahead forecasting of building electricity use: at midnight, forecast the next
24 hours for each building as a range (quantiles), not a single number, and say when that range
shouldn't be trusted.

Analysis and rigour matter more than raw accuracy. The aim is to show *when and why* the method
helps, with honest statistics, not to top a leaderboard.

## Approach

- **Backbone:** Chronos-2, a pretrained time-series model, forecasts from the last 168 hours.
- **Set A:** past days retrieved by recent load similarity ("days that started like today").
- **Set B:** past days retrieved by tomorrow's calendar ("days like tomorrow": weekday, bank
  holiday, term).
- **Analog ensemble:** the days that followed those neighbours form a second forecast.
- **Trust signal:** disagreement between Set A and Set B, plus the spread within each set.
- **Blend:** the trust signal weights the analog ensemble against the backbone.
- **Conformal prediction** calibrates the blended intervals.
- **Flag:** low-trust forecasts are flagged.
- **Stretch goal only:** an LLM agent that explains flags. Not started until the core is done.

## Research questions

- **RQ1:** Does neighbour disagreement predict error beyond the backbone and time of day?
- **RQ2:** Does the trust-weighted blend beat conformal alone and RAFT on uncertainty?
- **RQ3:** Where does it help most (day type, building type, history length)?
- **RQ4:** Can the trust signal flag untrustworthy forecasts?

How each one is measured: `docs/experiments.md`.

## Scope

- **Data:** BDG-2, main site Robin (UCL, London). Other sites (Bear, Fox, Rat) are used only to
  calibrate data-quality checks. Facts: `docs/data.md`.
- **Task:** 168 h in, 24 h out, issued at midnight, rolling. Split dates are set in
  `configs/splits.yaml` (rules: `.claude/rules/task-and-splits.md`).
- **Comparison:** every method, baselines included, uses the same loader, the same windows and the
  same evaluation code, and is wrapped in split conformal.
