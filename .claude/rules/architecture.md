# Architecture

- `notebooks/`: exploration
- `data/`: raw data (git-ignored)
- `src/data/`: loader, calendar features, splits, windowing
- `src/models/`: baselines and proposed model
- `src/retrieval/`: Set A, Set B, analog ensemble, trust signal
- `src/calibration/`: split and grouped conformal
- `src/eval/`: metrics, stats, risk–coverage
- `src/run.py`: config-driven runner (method × dataset × seed)
- `configs/`: splits, methods, k, ablation switches, seeds
- `tests/`: leakage and unit tests
- `results/`: one CSV row per method × building × day
