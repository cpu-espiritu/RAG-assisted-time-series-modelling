---
paths:
  - "src/**"
  - "configs/**"
  - "tests/**"
  - "notebooks/**"
---

# Code rules

- Never hard-code split dates: they live in `configs/`
- Every method uses the same data loader and evaluation module
- Reusable code goes in `src/`; notebooks are for exploration only
- All tables and plots are generated from `results/`, never typed by hand
- Fix and record random seeds (at least 3 for neural models)
- Mark temporary code or data with `# TEMP: <what> until <condition>`
  (e.g. `# TEMP: placeholder until the backbone is done`), and list every TEMP marker
  in `docs/architecture.md` under "Temporary and open items"
