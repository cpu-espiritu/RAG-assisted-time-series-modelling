---
name: log-experiment
description: Draft a git commit message that records an experiment (what changed, config, results, decisions, surprises), since commit messages feed the final report. Use after a run finishes or when the user asks to log or record results.
argument-hint: "[optional note]"
---

# /log-experiment

Draft a commit message for the current changes and the most recent run. Optional note: `$ARGUMENTS`.

Only draft it: don't stage, commit or push unless the user asks.

## Steps

1. **Gather facts, don't invent them.**
   - `git status` and `git diff --stat` (plus the diff itself where needed) for what changed.
   - Results: read them from `results/` (or the score table produced in this conversation).
     Never type numbers from memory. If no results exist, leave the Results section out
     and say so.
   - Config: the `configs/` file(s) used: method, dataset/site, split, k, ablation switches, seeds.
2. **Draft the message** in this format (wrap at 72 characters):

   ```
   <type>: <what was done, imperative, ≤ 50 chars>

   What: <1–3 lines on the change or experiment>

   Config: <method · dataset/site · split · k · ablations · seeds>

   Results (<split>, median across buildings):
   - <method>: CRPS x.xx, cov90 xx% (width x.x), MAE x.xx
   - <baseline>: ...

   Decision: <what we concluded or chose, and why>
   Surprise: <anything unexpected; omit the line if none>
   ```

   `<type>` is one of `feat`, `fix`, `exp` (experiment run), `refactor`, `docs`, `test`, `chore`.
   Report CRPS first (main metric); compare against at least one baseline on the same split.
3. **Check before showing:**
   - flag any change that could affect a `leakage.md` rule;
   - flag anything uncommitted that shouldn't go in (data, large outputs, secrets).
4. **Show the message** in a code block, ready to paste into `git commit -F -` or an editor,
   plus the files it should cover.
