# Project

Long-term goals and research questions. Must-follow rules (leakage, splits, metrics) live in
`.claude/rules/`; this file says what the project is for.

## Goal

Probabilistic day-ahead forecasting of building electricity use: at midnight, forecast the next
24 hours for each building as a range (quantiles), not a single number, and say when that range
shouldn't be trusted.

The project centres on **conflict between Set A and Set B**: how far apart the two sets of past
days are (the A–B gap), compared with how much the days within each set differ (the spread). Gap
and spread are kept as separate quantities throughout.

Analysis and rigour matter more than raw accuracy. The aim is to show *when and why* the method
helps, with honest statistics, not to top a leaderboard.

## Approach

- **Backbone:** Chronos-2, a pretrained time-series model, forecasts from the last 168 or 672
  hours (the pilot chooses), with tomorrow's calendar tags as a known future input.
- **Set A:** past days retrieved by recent load similarity ("days that started like today").
- **Set B:** past days retrieved by tomorrow's calendar ("days like tomorrow": weekday, bank
  holiday, term).
- **Analog ensemble:** the days that followed those neighbours form a second forecast.
- **Borrowing:** when a building has few similar days, neighbours can come from related
  buildings, under the same cut-off as its own days.
- **Conflict:** the A–B gap, compared with the spread within each set.
- **Conflict rule + blend:** conflict decides whether to average the two sets, choose one, or
  widen the interval; the result is blended with the backbone.
- **Conformal prediction** calibrates the blended intervals.
- **Flag (extension):** forecasts where conflict says the range can't be trusted are flagged.
- **Stretch goal only:** an LLM agent that explains flags. Not started until the core is done.

## Research questions

Provisional until the pilot is done.

- **RQ1 (Understand):** When Sets A and B conflict, does that predict error beyond Chronos-2's own
  uncertainty and time of day? Is the true load between them, near one, or outside both?
- **RQ2 (Improve):** Does using conflict to average, choose or widen beat a calendar-informed
  Chronos-2 and a tuned fixed blend on unusual days?
- **RQ3 (Borrow, supporting):** When a building has few similar days, does retrieving from related
  buildings help?
- **RQ4 (Flag, extension):** Does conflict spot untrustworthy forecasts better than Chronos-2's
  interval width?
- **Reported for every RQ:** day type, building type, history length.

How each one is measured: `docs/experiments.md`.

## Scope

- **Data:** BDG-2, main site Robin (UCL, London). Other sites (Bear, Fox, Rat) are used only to
  calibrate data-quality checks. Facts: `docs/data.md`.
- **Task:** 168 or 672 h in (the pilot chooses), 24 h out, issued at midnight, rolling. Split
  dates are set in `configs/splits.yaml` (rules: `.claude/rules/task-and-splits.md`).
- **Pilot first:** a 2016-only pilot decides the direction before any 2017 day is used
  (`docs/experiments.md`).
- **Comparison:** every method, baselines included, uses the same loader, the same windows and the
  same evaluation code, and is wrapped in split conformal.
