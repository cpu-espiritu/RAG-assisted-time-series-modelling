# Data leakage (never break these)

- Retrieved neighbours' futures must end before the forecast issue time
- Normalisation uses only the input window, never future values
- Tuning uses only the validation slice
- Conformal calibration uses only the calibration slice
- Score against raw meter data, not cleaned data
- No actual future weather in main results (upper-bound runs only, clearly labelled)
- Looking up an earlier test day as a neighbour is allowed; fitting, tuning or choosing anything
  on it is not
- The pilot tunes nothing and uses cut-offs set in advance
- Days borrowed from other buildings follow the same cut-off as the building's own days
- During the pilot, no 2017 day is a target, neighbour, plot or score
- Flag any change that could affect these before making it
