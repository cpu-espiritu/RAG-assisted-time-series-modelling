---
name: add-forecaster
description: Add a new forecasting model (Chronos-2 variant, statistical model or baseline) to src/models/, using windows and calendar tags from the shared loader, returning 24 h quantiles, with settings in configs/, scored on pilot days with src/eval/. Use when the user wants to try, add or compare a model.
argument-hint: "<model, e.g. chronos-2 672 h with calendar, seasonal naive>"
---

# /add-forecaster

Model to add: `$ARGUMENTS`. If unclear (variant, history length, calendar input on/off), ask once,
then proceed.

## Before writing anything

- **Check that `src/eval/` exists.** If it isn't built yet, say so and stop. Don't write a second
  scoring function, and don't fall back to the `notebooks/chronos_explore.ipynb` backtest: it
  scores all of 2017, including the calibration and test splits.
- **Check that the loader has pilot mode** (2016-only targets, growing memory; see the open items in
  `docs/architecture.md`). If not, say so and stop.
- Read `docs/architecture.md` and the rules in `.claude/rules/`: `task-and-splits.md` (pilot mode),
  `leakage.md`, `baselines.md`, `metrics.md`.

## Steps

1. **Implement** in `src/models/<name>.py`.
   - Input: windows and day tags from the shared loader (`src.data.build_dataset`,
     `Dataset.inputs(split)`); nothing read from `data/` directly.
   - Output: 24 h quantiles per window, at the quantile levels set in `configs/`.
   - Settings (model id, history length, calendar input on/off, quantile levels) come from a file
     in `configs/`, never hard-coded. The model loads once, outside the loop over windows.
   - Anything with fitted weights is fitted on the training period only (Jan–Oct 2016).
   - Docstring states the key settings.
2. **Chronos-2 specifics** (`chronos-forecasting` 2.3.2 is installed):
   - Model id `amazon/chronos-2`.
   - Calendar tags for the target day are a known future input. Check the installed package's API
     for known future inputs before writing the call; don't guess it.
   - Use the history length from the config (168 or 672 h); normalisation uses the input window only.
   - Time one call first and report the expected total runtime before the full run.
3. **Score** with `src/eval/` on pilot days only (2016 targets), through `src/run.py`. Pilot intervals
   are raw and labelled uncalibrated; after the pilot, every method gets the same split conformal.
   Report:
   - every score separately for unusual and ordinary days, with the number of separate events,
   - the same table for seasonal naive and the best Chronos-2 version on the same days.
4. **Summarise** in 2–4 bullets: better or worse than the baselines on unusual and ordinary days,
   caveats. Then offer `/log-experiment` and to update the matching row in `docs/experiments.md`.

Ask before installing anything new or downloading a model larger than ~500 MB.
