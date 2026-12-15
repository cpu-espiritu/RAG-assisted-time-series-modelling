---
paths:
  - "**/*.ipynb"
---

# Notebook rules

- Paths are relative to `notebooks/` (`../data/...`, `../outputs/...`).
- Prefer the NotebookEdit tool for cell changes; keep markdown cells short and factual,
  explaining *why* a step exists (like the frozen-meter note).
- Keep outputs small: print shapes, counts and summary tables, not whole DataFrames.
- Plot style: reuse the existing palette and rcParams so figures stay consistent:
  `BLUE = "#257de0"`, `ORANGE = "#f47230"`, `GREY = "#666666"`; no top/right spines,
  light grid, left-aligned titles, `layout="constrained"`. Units on y-axes (kWh).
- Once a function is used in two places (two notebooks, or a notebook and a script),
  move it to `src/` and import it.
- Outputs are stripped by the nbstripout git filter on commit; don't strip them by hand.
- After editing, run the notebook headless to confirm it still executes top to bottom:
  `jupyter nbconvert --to notebook --execute --output-dir outputs --output check notebooks/<name>.ipynb`.
