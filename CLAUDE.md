# CLAUDE.md

## Commands

Run everything from the repo root. Python 3.12, venv in `.venv/`.

### Environment

- First time: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
- Every session: `source .venv/bin/activate`
- Once per clone, with the venv active: `nbstripout --install` (strips notebook outputs on commit)
- Use `python3`, not `python` (macOS)
- Run setup commands (installs, `nbstripout --install`) in the terminal, not in notebook cells
- Claude: each shell command starts fresh, so prefix with `source .venv/bin/activate &&`
  or call `.venv/bin/python3` directly

### Data

- Build the shared dataset: `python3 -m src.data.loader configs/data/bdg2_robin.yaml`
- Ignore the cache: add `--rebuild`

### Tests

- All: `python3 -m pytest -q`
- One file: `python3 -m pytest tests/test_data.py -q`
- One test: `python3 -m pytest tests/test_data.py::test_missing_mask -q`
- By name: `python3 -m pytest -k flatline -q`
- Stop at first failure: add `-x`
- CI: GitHub Actions runs all tests on every push (`.github/workflows/tests.yml`), on made-up data only.
  If a test needs a new package, add it to `requirements-test.txt`

### Notebooks

- Open: `jupyter lab`
- Check one runs top to bottom (headless):
  `jupyter nbconvert --to notebook --execute --output-dir outputs --output check notebooks/<name>.ipynb`

## Project

Final-year project: probabilistic day-ahead forecasting of building
electricity use (BDG-2, Robin site). Must-follow rules are in `.claude/rules/`.

## Docs

Read the doc a task needs before starting it; they aren't loaded automatically.

| Doc                    | Holds                                         | Read it when                                           |
| ---------------------- | --------------------------------------------- | ------------------------------------------------------ |
| `docs/project.md`      | Long-term goals and research questions        | Planning work or judging what matters                  |
| `docs/architecture.md` | Target design, with a status for each part    | Building or changing any component                     |
| `docs/data.md`         | Current facts about the data                  | Touching the loader, configs, masking or data analysis |
| `docs/decisions.md`    | Decision history, appended                    | Before reversing an earlier choice                     |
| `docs/experiments.md`  | Experiment plan, with results as they come in | Before running or recording an experiment              |

Keep them current:

- When a component's status changes, update it in `docs/architecture.md`.
- Append each decision to the bottom of `docs/decisions.md`; never rewrite old entries.
- Fill results into `docs/experiments.md` from `results/` or notebook output, never from memory.
- When the data config changes, re-run the loader and update `docs/data.md`.
