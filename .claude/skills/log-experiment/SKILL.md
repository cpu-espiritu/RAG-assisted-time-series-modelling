---
name: log-experiment
description: Append a scored backtest run (series, model config, protocol, MAE/MASE) to experiments/log.md so results stay comparable over time. Use after a backtest finishes or when the user asks to record results.
argument-hint: "[optional note]"
---

# /log-experiment

Record the most recent scored run from this conversation. Optional note: `$ARGUMENTS`.

If no score table was produced in this conversation, ask which run to log; don't invent
or re-derive numbers.

## Steps

1. Gather:
   - date (today, `YYYY-MM-DD`), `git rev-parse --short HEAD`, and `dirty` if
     `git status --porcelain` lists tracked changes;
   - series: site total or building column, plus masking settings (`MIN_HOURS`, `MIN_METERS`);
   - protocol: `FIRST_ORIGIN`, horizon, step, number of origins, scored hours;
   - each model: name and key params (model id, context hours, point forecast choice);
   - metrics per model from the `score()` table: MAE, RMSE, WAPE %, MASE.
2. Append (never rewrite earlier entries) to `experiments/log.md`, newest at the bottom:

   ```markdown
   ## YYYY-MM-DD · <series> · <new model> vs seasonal_naive
   - commit: `abc1234` (dirty)
   - masking: MIN_HOURS=12, MIN_METERS=10
   - protocol: origins daily from 2017-01-01, horizon 24, step 24 · 364 origins · 8,700 h scored
   - models: chronos-2 (context 2048 h, median); seasonal_naive (lag 168)

   | model | MAE | RMSE | WAPE % | MASE |
   |---|---|---|---|---|
   | ... | ... | ... | ... | ... |

   Notes: <one or two lines: what changed vs the previous entry, anything odd>
   ```
3. Show the appended entry. Don't commit unless asked.
