# pxe321

Hourly electricity forecasting on the Building Data Genome 2 (BDG2) meter data.
The aim is to compare Amazon Chronos (`chronos-forecasting>=2.0`) against simple
baselines on a fair rolling-origin backtest. Work starts with the Robin site (campus total);
single buildings come next.

## Layout

- `data/`: raw input (`electricity_cleaned.csv`, 175 MB, wide). Gitignored and read-only.
- `notebooks/`: exploration. `chronos_explore.ipynb` holds the current pipeline:
  load → frozen-meter masking → ACF/MSTL → rolling-origin backtest.
- `src/`: reusable code, moved out of notebooks once it stabilises (empty so far).
- `outputs/`: derived files and figures (gitignored).
- `experiments/log.md`: one entry per scored run, appended by `/log-experiment`.

## Commands

```bash
source .venv/bin/activate                 # or call .venv/bin/python directly
jupyter lab                               # interactive work
jupyter nbconvert --to notebook --execute --inplace notebooks/chronos_explore.ipynb  # headless run
```

Notebook outputs are stripped on commit by the nbstripout git filter (already installed).

## Working rules

- Path-scoped rules in `.claude/rules/` load automatically:
  `data.md` (dataset facts, masking), `evaluation.md` (backtest protocol), `notebooks.md` (style).
- Project skills: `/data-check <site or meter>`, `/add-forecaster <model>`, `/log-experiment`.
- Never load the raw CSV into context; inspect it with pandas (`usecols`, `nrows`).
- Ask before adding a dependency to `requirements.txt`.
- Any score you report must come with the `seasonal_naive` score on the same origins.
