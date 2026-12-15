# Data leakage (never break these)

- Retrieved neighbours' futures must end before the forecast issue time
- Normalisation uses only the input window, never future values
- Tuning uses only the validation slice
- Conformal calibration uses only the calibration slice
- Score against raw meter data, not cleaned data
- No actual future weather in main results (upper-bound runs only, clearly labelled)
- Flag any change that could affect these before making it
