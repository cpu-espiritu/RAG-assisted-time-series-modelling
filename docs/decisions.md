# Decisions

History, appended as each decision is made. Oldest first; add new entries at the bottom and don't
rewrite old ones. If a decision is reversed, add a new entry that says so.

Entry format:

```
## YYYY-MM-DD · Short title
- **Decision:** what was chosen
- **Why:** the evidence or reason
- **Rejected:** alternatives and why not (or "not recorded")
- **Source:** commit hash, notebook or config
```

---

## 2026-12-15 · Faulty-hour rule for the exploration notebook
- **Decision:** on the cleaned file, an hour is faulty when 10+ meters are frozen for 12+ hours,
  plus the clock-change and new-year glitches. Only real hours are scored.
- **Why:** the "cleaned" file isn't clean: many Robin meters repeat one value for days or weeks;
  the longest block (8 Mar–20 Apr 2016) has 26 of 44 complete meters flat.
- **Rejected:** not recorded.
- **Source:** `22eb657`, `notebooks/chronos_explore.ipynb`

## 2026-12-15 · Experiments are recorded in commit messages
- **Decision:** `/log-experiment` drafts a commit message instead of writing `experiments/log.md`.
- **Why:** commit messages feed the final report; one record instead of two.
- **Rejected:** a separate log file (removed).
- **Source:** `f023a4a`

## 2026-12-15 · Raw timestamps are local wall-clock time
- **Decision:** `timestamps: local`, with a check on every build that stops if the data disagrees.
- **Why:** summer and winter weekday profiles align with no shift (correlation 0.993).
- **Rejected:** treating them as UTC.
- **Source:** `a4c5540`, `configs/data/bdg2_robin.yaml`

## 2026-12-15 · Interpolation never crosses the issue time
- **Decision:** a gap that runs up to midnight is forward-filled inside the input window instead
  of interpolated (`windowing.no_lookahead`).
- **Why:** interpolating would use the first reading after the issue time (leakage). Covered by a
  perturbation test.
- **Rejected:** plain linear interpolation across the window edge.
- **Source:** `a4c5540`

## 2026-12-15 · Memory bank fixed to Jan–Oct 2016
- **Decision:** neighbours come only from the memory split; the last neighbour future ends
  2016-11-01 00:00.
- **Why:** every neighbour's future then ends before any validation, calibration or test issue time.
- **Rejected:** a rolling memory bank that grows into later splits.
- **Source:** `a4c5540`, `configs/splits.yaml`

## 2026-12-15 · Data-quality checks use the full series
- **Decision:** meter selection uses availability over the whole period, and stuck runs are
  detected on the full series.
- **Why:** these are data-quality decisions, not load values, so they don't leak the target.
- **Rejected:** not recorded.
- **Source:** `a4c5540`

## 2026-12-16 · `.gitignore` rule anchored to `/data/`
- **Decision:** `data/` became `/data/`.
- **Why:** the unanchored rule also matched `src/data/` and `configs/data/`, which were never
  committed.
- **Rejected:** n/a.
- **Source:** `805dab2`

## 2026-12-16 · How data-quality thresholds are calibrated
- **Decision:** calibrate against the clean reference sites (Bear, Fox, Rat) with their known
  stuck meters excluded, and report the result as a "flag rate on clean sites" (an upper bound on
  false flags). Thresholds derived from data are fitted on the memory split only. Checks that
  can't fire on Robin are kept as quick checks, not tuned. Each chosen value is written to the
  config with a one-line reason (`src/data/config_io.set_config_value`).
- **Why:** honest framing (some runs on clean sites are real faults) and thresholds set in advance.
- **Rejected:** treating the clean sites as fault-free; fitting percentiles on all the data.
- **Source:** `e8cddfd`, `notebooks/threshold_checks.ipynb`

## 2026-12-16 · Calibrated thresholds on raw data
- **Decision:** `flatline_hours` 24 → 18; `max_interp_hours` 3 → 8; meter coverage (90%), site
  outage and resolution thresholds kept.
- **Why:** 18 h is the shortest run with clean-site flag rate ≤ 0.1% (0.091%). Linear fill beats
  the week-earlier copy up to 8 h. Coverage gives the same 51 meters anywhere from 51% to 99%.
- **Rejected:** the earlier values (24 h, 3 h), which were set before calibration.
- **Source:** `e8cddfd`, `configs/data/bdg2_robin.yaml`

## 2026-12-16 · Clock-change days are kept
- **Decision:** a clock-change day keeps its 23 real hours; only the odd slot is unscored.
- **Why:** a clock change isn't a fault.
- **Rejected:** dropping the whole day.
- **Source:** `e8cddfd`

## 2026-12-16 · Separate flatline threshold for low-resolution meters
- **Decision:** meters with ≤ 20 distinct readings get `flatline_hours_low_res: 72`.
- **Why:** a coarse meter repeats the same reading for hours as a matter of course. No such meter
  exists on Robin or the reference sites, so 72 h isn't calibrated.
- **Rejected:** one threshold for every meter.
- **Source:** `e8cddfd`

## 2026-12-19 · `docs/` folder for project context
- **Decision:** project overview and architecture moved from `.claude/rules/` into `docs/` (read on
  demand); commands moved into `CLAUDE.md`; personal preferences into a git-ignored
  `CLAUDE.local.md`. Temporary code and data are marked `TEMP:` and listed in
  `docs/architecture.md`.
- **Why:** rules hold only must-follow instructions; one copy of each fact; longer context costs
  nothing until a task needs it.
- **Rejected:** loading every doc in every session (`@` imports); keeping rule and doc copies side
  by side.
- **Source:** this commit

## 2026-12-21 · UCL closures and terms checked against UCL notices
- **Decision:** closures list full closed days only (UCL shuts at 17:30 the evening before each
  start date, and that evening stays a workday). Easter closures added alongside Christmas. Each
  closure and term carries a source label: `CONFIRMED` (UCL notice or handbook), `ESTIMATE` (usual
  UCL pattern) or `INCOMPLETE`. Christmas 2016 now starts 24 Dec, not 23 Dec; term 1 starts
  26 Sep 2016 / 25 Sep 2017, not 3 Oct / 2 Oct.
- **Why:** the earlier dates were written from memory. Set B matches on these tags, so a wrong
  closure pulls the wrong neighbour days.
- **Rejected:** tagging the half-day before a closure as a closure, because most of that day runs
  normally.
- **Open:** 2016-17 terms (`ESTIMATE`) and Easter 2017 (`INCOMPLETE`, in the test split) still
  need a source.
- **Source:** this commit, `configs/calendars/robin.yaml`

## 2026-12-21 · Direction: conflict between Sets A and B (provisional)
- **Decision:** the project centres on conflict between Set A (load similarity) and Set B
  (calendar): the A–B gap compared with the spread within each set, kept as separate quantities.
  Research questions rewritten around it; provisional until the pilot is done.
- **Why:** two-view retrieval, spread-based intervals, per-forecast blending and abstention are
  already published; no paper found so far uses the gap between two separately keyed sets.
  STRAF's full text is still to be checked.
- **Rejected:** the earlier RQ2 (trust-weighted blend vs conformal alone and RAFT), because RAFT
  gives point forecasts and the closest rival, a tuned fixed blend, was missing.
- **Source:** this commit, `docs/project.md`, `docs/experiments.md`

## 2026-12-21 · Growing memory bank (reverses 2026-12-15)
- **Decision:** memory grows daily in every split, for the pilot and the final protocol: a day can
  be a neighbour once its 24 h ended before the issue time. Calibration forecasts use the same rule
  as test forecasts, and every retrieval method, RAFT included, gets the same memory. Training
  stays fixed on Jan–Oct 2016 for anything with fitted weights. An earlier test day can be looked
  up as a neighbour but never fitted, tuned or chosen on. Split dates are unchanged.
- **Why:** the fixed Jan–Oct 2016 bank holds no December closure, so Set B could never match a
  Christmas day.
- **Rejected:** the fixed Jan–Oct 2016 bank (kept as an ablation).
- **Source:** this commit, `.claude/rules/task-and-splits.md`, `.claude/rules/leakage.md`

## 2026-12-21 · Pilot uses 2016 targets only
- **Decision:** until the direction is chosen, targets are 2016 days only; no 2017 day is a
  target, neighbour, plot or score. The pilot tunes nothing and uses cut-offs set in advance.
- **Why:** choosing a direction on 2017 results would use up the test split.
- **Rejected:** choosing the direction on 2017 results.
- **Known exposure:** seasonal naive was already scored on 2017 in
  `notebooks/chronos_explore.ipynb`, and the data checks use the full series. Pilot targets include
  Nov–Dec 2016, which is later used for tuning. The pilot tunes nothing, but the direction will have
  been chosen partly on those days.
- **Source:** this commit, `.claude/rules/task-and-splits.md`

## 2026-12-21 · Tests run on GitHub Actions at every push
- **Decision:** every push runs the test suite on GitHub Actions with Python 3.12.4 and only the four
  packages the tests import (`requirements-test.txt`). It uses made-up data: no BDG-2, no experiments,
  no Chronos-2 and no secrets.
- **Why:** the leakage tests only protect the results if they run on every change, and a clean machine
  also catches packages that happen to be installed on the laptop.
- **Rejected:** GitLab CI, because CI/CD is disabled on the university project; installing the full
  `requirements.txt`, because it pulls in Chronos-2 and PyTorch, which the tests don't use.
- **Source:** this commit, `.github/workflows/tests.yml`, `requirements-test.txt`

## 2026-12-27 · Pilot intervals are scored raw
- **Decision:** pilot forecasts are scored without conformal calibration and labelled uncalibrated.
  Split conformal starts after the pilot, for every method.
- **Why:** the calibration slice is Jan–Mar 2017, and the pilot can't use any 2017 day.
- **Rejected:** rolling conformal on earlier 2016 days (an extra component, and fewer scored days).
- **Source:** `configs/pilot.yaml`, `.claude/rules/baselines.md`

## 2026-12-27 · Chronos-2's calendar input is one working/non-working series
- **Decision:** the calendar input is `is_nonworking` (weekend, bank holiday or closure) as a 0/1
  series over the history and the target day.
- **Why:** Chronos-2 learns what a tag means from the history it is given. A category it hasn't seen
  there is encoded as the average load, so a "holiday" tag would say nothing; a 0/1 holiday tag that
  is constant in the history gets scaled to an extreme value. Weekends make this series vary.
- **Rejected:** separate holiday, closure and first-day-back tags (reasons above); term tags, because
  the 2016-17 term dates are still estimates.
- **Consequence:** the model isn't told that a day is the first one back, only that it is a workday.
- **Source:** `src/models/chronos2.py`

## 2026-12-27 · Pilot test T2 settings, fixed before scoring
- **Decision:** a 672 h input may have up to 96 h of week-earlier fill, and the 168 h rule must pass
  too, so every method scores the same building-days. Quantiles are 0.05–0.95 in steps of 0.05; CRPS
  is twice the mean pinball loss over them. Seasonal naive's spread is its own week-on-week errors at
  that hour of day in the 672 h input. The best Chronos-2 is the one with the lowest median CRPS over
  all pilot days; T2 passes if its median unusual/ordinary CRPS ratio across buildings is 1.25+.
- **Why:** 96 h is the same share of 672 h as 24 h is of 168 h. Choosing the best version on all days
  keeps the choice separate from the ratio being tested.
- **Rejected:** different days for each history length; choosing the version by its unusual-day score.
- **Source:** `configs/pilot.yaml`, `src/eval/summary.py`

## 2026-12-27 · T2 follow-up checks describe the result, they don't decide it
- **Decision:** four checks were added after T2 was scored: the worst 10% of days in each building,
  80% range width against MAE, error by position in a closure, and total error / total load. They
  have no pass mark, and T2 stays a no go. Definitions were fixed before their results were seen: a
  first day off is the first date of an event, middle days are all later days off, "near an event" is
  1 day before to 7 days after. Position ratios use each building's ordinary-day CRPS.
- **Why:** the checks were chosen knowing the T2 scores, so a good-looking number here can't overturn
  a threshold set in advance. The percentage version is over 1.25, but T2 was defined in kWh.
- **Rejected:** CRPS as the error in the range check, because CRPS already contains the width;
  averaging daily percentages, because near-empty days would dominate.
- **Source:** `configs/pilot.yaml` (`diagnostics`), `src/eval/diagnostics.py`

## 2026-12-29 · How the growing memory works
- **Decision:** `GrowingMemory.at(issue_time)` is the only way to read past days. Yesterday counts,
  because its 24 h end exactly at the midnight the forecast is issued. Complete days without a usable
  input (1–7 Jan 2016, or a gappy week before) are kept with an empty input. Set A compares the last
  168 h by default (`memory.input_hours`). The fixed Jan–Oct 2016 days are now `training_set()`,
  for fitted weights only.
- **Why:** asking by issue time means a method can't see a later day by forgetting to filter. Set B
  matches on the calendar and needs no input, and without 1–7 Jan some buildings have no closure day
  before Easter. With 168 h, days are usable from 8 Jan; with 672 h, only from 29 Jan.
- **Rejected:** handing out all days with an end time for each method to filter; dropping days without
  an input; 672 h matching as the default.
- **Consequence:** later days of a closure can look up its earlier days (25 Dec can find 24 Dec). They
  are one event, so results must keep counting events, not days.
- **Source:** `src/data/memory.py`, `configs/pilot.yaml`, `tests/test_memory.py`

## 2026-12-29 · Easter 2017 closure and 2016-17 terms settled
- **Decision:** the Easter 2017 closure is 13-19 Apr (reopened Thu 20 Apr), not 14-17 Apr. The 2016-17
  term dates stay as they were, now with sources. A new label, `SUPPORTED`, replaces `ESTIMATE` and
  marks the starts of term 1 2016 (26 Sep) and term 3 2017 (24 Apr): usual UCL pattern, fits UCL's
  other dates that year, but no UCL page stating the date was found. Both are accepted for Set B. This
  closes the open item from 2026-12-21.
- **Why:** UCL staff news of 29 Mar 2017 (seen as a copy on restless.org.uk) gives the closure; the
  CLIE handbook 2016-17 and the exam period give the other term dates. Set B matches on these tags, so
  they had to be settled first.
- **Rejected:** labelling the two term starts `CONFIRMED`, because no source states them.
- **Effect:** day tags change on 13-20 Apr 2017 only (test split). No 2016 tag changes, so T2 stands.
- **Source:** `2199c5b`, `configs/calendars/robin.yaml`
