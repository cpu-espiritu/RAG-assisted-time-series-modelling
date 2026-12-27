# Baselines

## Pilot

- Seasonal naive (same hour last week)
- Chronos-2 (168/672 h history, calendar input on/off)
- One combined set (same day type, then nearest load shape)
- Plain 50/50 blend, not tuned
- Intervals are scored raw and labelled uncalibrated: the calibration slice is 2017, which the pilot
  can't use

## After the pilot

- Fixed blend tuned on validation (main rival for RQ2)
- 7-day average with spread
- DLinear (via Time-Series-Library)
- RAFT (public code; SERAF code is not available), with the same growing memory as our sets
- Every method, ours included, gets the same split conformal
