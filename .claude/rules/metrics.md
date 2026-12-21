# Metrics

- Point: MAE, NRMSE
- Distribution: CRPS (main metric)
- Intervals: coverage and width at 50/80/90%, Winkler score
- Calibration: PIT histograms
- Report every score separately for unusual and ordinary days
- Always give the number of separate events, not just days
- RQ1: error against the A–B gap within hour-of-week slots, at similar Chronos-2 interval width
- RQ1: landing position (0 = Set A, 1 = Set B, outside 0–1 = both wrong)
- RQ2: ceiling check, best choice in hindsight against the same check with random days
- RQ4: risk–coverage against random skipping and Chronos-2 interval width
- Efficiency: inference time, memory
- Stats: median across buildings, bootstrap CIs, paired Wilcoxon (buildings on one site aren't independent)
