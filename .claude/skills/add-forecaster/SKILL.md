---
name: add-forecaster
description: Add a new forecasting model (Chronos variant, statistical model or baseline) as an f(history, horizon) function in src/forecasters.py and score it against seasonal_naive in the rolling-origin backtest. Use when the user wants to try, add or compare a model.
argument-hint: "<model, e.g. chronos-2, chronos-bolt-small, ETS>"
---

# /add-forecaster

Model to add: `$ARGUMENTS`. If unclear (size, variant, context length), ask once, then proceed.

Follow `.claude/rules/exploration/backtest.md` (contract, no leakage, reporting).

## Steps

1. **Read first:** `src/forecasters.py` if it exists, and the backtest cells of
   `notebooks/chronos_explore.ipynb` (`seasonal_naive`, `rolling_origin`, `score`).
2. **Implement** in `src/forecasters.py` (create it with `seasonal_naive` moved in if missing).
   - Signature `f(history: pd.Series, horizon: int) -> np.ndarray`.
   - Models with parameters: a factory returning the function, e.g.
     `make_chronos(model_id, context_hours=...)`, so the config is explicit and the model
     loads once, outside the backtest loop.
   - Docstring states the key settings (model id, context length, point forecast choice).
3. **Chronos specifics** (`chronos-forecasting` 2.x is installed):
   - `from chronos import BaseChronosPipeline`;
     `BaseChronosPipeline.from_pretrained(model_id, device_map="mps" or "cpu")`.
     Model ids: `amazon/chronos-2`, `amazon/chronos-bolt-{tiny,mini,small,base}`,
     `amazon/chronos-t5-*`.
   - Pass only the last `context_hours` of `history` (state the value; default 2048 h or the
     model's max) as a float32 array/tensor.
   - Point forecast = 0.5 quantile from `predict_quantiles(..., prediction_length=horizon,
     quantile_levels=[0.1, 0.5, 0.9])`. Keep the 0.1/0.9 quantiles available for later.
   - The backtest calls the model ~365 times; time one call first and report the expected
     total runtime before launching the full run.
4. **Wire into the notebook:** import from `src` (add `sys.path` insert of `..` if needed),
   add to the `forecasters` dict next to `seasonal_naive`. Don't change origins/horizon/step.
5. **Run** the backtest (notebook cells or a script using the same functions) and show:
   - the `score()` table with both models plus origin count,
   - MAE by forecast day for both models, and the 10 worst days of the new model.
6. **Summarise** in 2–4 bullets: better/worse than seasonal naive on MASE, where it wins and
   loses, caveats. Then offer `/log-experiment`.

Ask before installing anything new or downloading a model larger than ~500 MB.
