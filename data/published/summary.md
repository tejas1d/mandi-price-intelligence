| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |
|---|---|---|---|---|---|---|
| cotton | 7d | prophet | 9 | 2.66 % | -11% | 11% |
| cotton | 7d | naive | 30 | 3.13 % | +0% | 0% |
| cotton | 7d | lightgbm | 30 | 3.43 % | -11% | 13% |
| cotton | 7d | moving_avg_7 | 30 | 4.02 % | -23% | 10% |
| cotton | 14d | naive | 30 | 4.85 % | +0% | 0% |
| cotton | 14d | lightgbm | 30 | 4.95 % | -3% | 43% |
| cotton | 14d | moving_avg_7 | 30 | 5.21 % | -5% | 30% |
| cotton | 14d | prophet | 9 | 5.26 % | -4% | 11% |
| soybean | 7d | prophet | 9 | 4.83 % | -5% | 11% |
| soybean | 7d | naive | 56 | 5.50 % | +0% | 0% |
| soybean | 7d | lightgbm | 56 | 6.00 % | -14% | 21% |
| soybean | 7d | moving_avg_7 | 56 | 6.29 % | -17% | 18% |
| soybean | 14d | prophet | 9 | 7.44 % | -6% | 33% |
| soybean | 14d | naive | 56 | 8.64 % | +0% | 0% |
| soybean | 14d | lightgbm | 56 | 8.94 % | -6% | 36% |
| soybean | 14d | moving_avg_7 | 56 | 9.16 % | -6% | 27% |
| tur | 7d | prophet | 6 | 2.65 % | -8% | 0% |
| tur | 7d | naive | 34 | 3.49 % | +0% | 0% |
| tur | 7d | moving_avg_7 | 34 | 3.60 % | -8% | 38% |
| tur | 7d | lightgbm | 34 | 3.81 % | -6% | 29% |
| tur | 14d | naive | 35 | 5.41 % | +0% | 0% |
| tur | 14d | moving_avg_7 | 35 | 5.41 % | -1% | 46% |
| tur | 14d | prophet | 6 | 5.49 % | -17% | 0% |
| tur | 14d | lightgbm | 35 | 5.56 % | -0% | 49% |

Model choice (14-day horizon): each series picks its model on the older half of the cutoffs and is scored on the newer half.

| Crop | Series | Picked a model over naive | Median skill where picked | Same models on held-out cutoffs | Still ≥ 5% held out |
|---|---|---|---|---|---|
| cotton | 30 | 26 | +16.3% | -5.8% | 3 |
| soybean | 56 | 37 | +7.2% | -8.3% | 9 |
| tur | 35 | 26 | +11.4% | +6.4% | 14 |

Backtest: 24 rolling cutoffs, 14 days apart, per series.
Signals today: {'SELL': 115, 'HOLD': 6}.
Cleaning: raw_rows=275475, dropped_other_commodity=0, dropped_missing_or_zero=0, fixed_per_kg_units=12, dropped_out_of_range=6, fixed_min_max_swapped=1, dropped_duplicates=2231, dropped_outliers=1957, clean_rows=291529.
