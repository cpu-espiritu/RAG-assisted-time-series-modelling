---
paths:
  - "notebooks/chronos_explore.ipynb"
---

> **Warning: seasonal naive only.** This backtest scores all of 2017, including the calibration
> and test splits, so no other model is run or tuned here. New models go in `src/models/`
> (`/add-forecaster`).

> Exploration notebook only: it uses `electricity_cleaned.csv` and point forecasts.
> The thesis pipeline in `src/` follows `leakage.md`, `docs/data.md`, `task-and-splits.md` and `metrics.md`.

# Evaluation rules

## Forecaster contract
- A forecaster is `f(history: pd.Series, horizon: int) -> np.ndarray` of length `horizon`
  (point forecast, kWh). `history` is hourly, gap-free, and ends the hour before the origin.
- It must use nothing but `history`: no global `y`, no future covariates, no fitting on the
  full series. Anything fitted (scalers, models) is fitted inside the call or on pre-origin data.

## Backtest protocol (`rolling_origin`)
- Expanding window, origins at midnight every day from `FIRST_ORIGIN = "2017-01-01"`,
  `horizon = 24`, `step = 24`, unless the change is the point of the experiment.
- Input is `y`; targets come from `y_true`. Faulty hours (NaN in `y_true`) are dropped
  from scoring, never filled.
- MASE scale: lag-168 MAE of `y_true` **before** `FIRST_ORIGIN` only.

## Reporting
- Always score `seasonal_naive` on the same origins and show it in the same table.
- Report MAE, RMSE, WAPE %, MASE, scored hours and number of origins (the `score()` columns).
- Say which series (site total or building), and any non-default settings
  (context length, model size, horizon).
- Look at the worst days (`nlargest` of daily MAE) before drawing conclusions; check whether
  they sit next to masked windows or holidays.
- Record finished runs with `/log-experiment`.
