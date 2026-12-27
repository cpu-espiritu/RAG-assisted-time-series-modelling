# Task and splits

## Final

- 168 or 672 hours in (chosen by the pilot) → 24 hours out, issued at midnight, rolling
- Training: Jan–Oct 2016, fixed. Anything with fitted weights uses only this
- Memory: grows daily, in every split. A day can be a neighbour once its 24 h ended before the
  issue time
- Validation: Nov–Dec 2016
- Calibration: Jan–Mar 2017
- Test: Apr–Dec 2017
- Target dates don't change. Tuning stays on validation, conformal on calibration, and all
  settings are frozen before the test split is scored
- Calibration forecasts use the same growing memory rule as test forecasts
- Every retrieval method, RAFT included, gets the same growing memory

## Pilot mode (current, until the final direction is chosen)

- Targets are 2016 days only; no 2017 window is returned, plotted or scored
- Memory grows daily: a neighbour is allowed once its 24 h ended before the issue time
- History is 168 or 672 h, compared on the same target days
- Unusual day: bank holiday, closure day, or first working day after either
- Conflict day: the A–B gap is larger than the spread within each set
