# Project overview

- Final-year project: probabilistic day-ahead forecasting of building electricity use
- Forecast is a range (quantiles), not a single number
- **Set A:** past days retrieved by recent load similarity
- **Set B:** past days retrieved by tomorrow's calendar (weekday, bank holiday, term)
- **Trust signal:** A-vs-B disagreement + within-set spread
- Trust signal weights the blend of the analog ensemble with a Chronos-2 backbone
- Conformal prediction calibrates the intervals
- Low-trust forecasts are flagged
- Stretch goal only: LLM agent that explains flags (don't start until the core is done)
- Analysis and rigour matter more than raw accuracy

## Research questions

- **RQ1:** Does neighbour disagreement predict error beyond the backbone and time of day?
- **RQ2:** Does the trust-weighted blend beat conformal alone and RAFT on uncertainty?
- **RQ3:** Where does it help most (day type, building type, history length)?
- **RQ4:** Can the trust signal flag untrustworthy forecasts?

## Pipeline

```
raw meters → data loader → memory bank / input windows / calibration set / ground truth
memory bank → Set A + Set B → analog ensemble + trust signal
input windows → Chronos-2
ensemble + Chronos-2 → blend → conformal → forecast + flag → evaluation
```
