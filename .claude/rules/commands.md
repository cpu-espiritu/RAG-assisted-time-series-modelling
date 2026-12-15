# Commands

- Use `python3`, not `python` (macOS)
- Activate the venv first: `source .venv/bin/activate`
- Install dependencies: `pip install -r requirements.txt`
- `nbstripout` strips notebook outputs on commit (install inside the venv)
- Run setup commands in the terminal, not in notebook cells
- Run tests: `python3 -m pytest -q`
- Build the shared dataset: `python3 -m src.data.loader configs/data/bdg2_robin.yaml` (`--rebuild` ignores the cache)
