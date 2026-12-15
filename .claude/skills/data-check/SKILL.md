---
name: data-check
description: Audit one BDG2 site or meter in data/electricity_cleaned.csv for missing hours, frozen (forward-filled) meters and clock-change glitches, and report how much would be masked. Use before modelling a new site or building, or after changing masking thresholds.
argument-hint: "<site prefix or meter column, e.g. Robin or Robin_education_Leslie>"
---

# /data-check

Target: `$ARGUMENTS` (a site prefix such as `Robin`, or one meter column). If empty, ask.

Follow `.claude/rules/exploration/data.md`. Never read the CSV with Read/cat; load it with pandas through
`.venv/bin/python`, and only the columns you need.

## Steps

1. **Resolve columns.** Read the header only (`nrows=0`). A target with no underscore is a site:
   select with `^{site}_`. Otherwise it must be an exact column name. If nothing matches, list
   the closest site prefixes and stop.
2. **Load** `usecols=["timestamp", *cols]`, `parse_dates=["timestamp"]`, then
   `.set_index("timestamp").asfreq("h")`.
3. **Coverage:** first/last timestamp, hours; per meter, missing hours. For a site:
   meters total vs complete (no NaN), and which meters are incomplete with their missing count.
4. **Frozen runs:** use the notebook's definition (`MIN_HOURS = 12`):
   ```python
   def is_frozen(s):
       run = s.ne(s.shift()).cumsum()
       return s.groupby(run).transform("size") >= MIN_HOURS
   ```
   Site: hours with `>= MIN_METERS (10)` complete meters frozen. Meter: hours where it is frozen.
   List frozen windows of 24 h or more (start, end, length, meters frozen).
   Also report runs of exact zeros separately, since a zero run may be a real shutdown.
5. **Glitches:** values at 2016-01-01 00:00, 2017-01-01 00:00, 2016-10-30 01:00,
   2017-03-26 02:00, 2017-10-29 01:00, compared with the same hour a week earlier.
6. **Masked share:** % of hours faulty, by year and overall.

## Output

A short report (no full DataFrame dumps):
- one summary table (meters, complete, span, % missing, % frozen, % masked per year),
- the long frozen windows,
- 2–4 bullet findings, including anything that argues for changing `MIN_HOURS`/`MIN_METERS`
  (e.g. many 6–11 h runs, or a site with fewer than 10 meters, where the site rule can't fire).

Run the check as a throwaway script; don't edit notebooks or `src/` unless asked.
