| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |
|---|---|---|---|---|---|---|
| cotton | 7d | naive | 30 | 2.77 % | +0% | 0% |
| cotton | 7d | prophet | 9 | 2.79 % | -12% | 11% |
| cotton | 7d | lightgbm | 30 | 2.96 % | -13% | 20% |
| cotton | 7d | moving_avg_7 | 30 | 3.49 % | -23% | 13% |
| cotton | 14d | naive | 30 | 4.49 % | +0% | 0% |
| cotton | 14d | lightgbm | 30 | 4.77 % | -8% | 23% |
| cotton | 14d | moving_avg_7 | 30 | 4.79 % | -4% | 33% |
| cotton | 14d | prophet | 9 | 5.00 % | -11% | 11% |
| soybean | 7d | prophet | 9 | 4.65 % | -4% | 11% |
| soybean | 7d | naive | 56 | 5.27 % | +0% | 0% |
| soybean | 7d | lightgbm | 56 | 5.79 % | -16% | 14% |
| soybean | 7d | moving_avg_7 | 56 | 6.18 % | -20% | 16% |
| soybean | 14d | prophet | 9 | 7.24 % | -6% | 22% |
| soybean | 14d | naive | 56 | 8.14 % | +0% | 0% |
| soybean | 14d | lightgbm | 56 | 8.73 % | -10% | 29% |
| soybean | 14d | moving_avg_7 | 56 | 8.77 % | -7% | 18% |
| tur | 7d | prophet | 6 | 3.11 % | -10% | 33% |
| tur | 7d | naive | 39 | 3.70 % | +0% | 0% |
| tur | 7d | moving_avg_7 | 39 | 3.95 % | -8% | 26% |
| tur | 7d | lightgbm | 39 | 4.06 % | -8% | 21% |
| tur | 14d | prophet | 6 | 4.51 % | -21% | 0% |
| tur | 14d | naive | 39 | 4.70 % | +0% | 0% |
| tur | 14d | moving_avg_7 | 39 | 4.77 % | -0% | 41% |
| tur | 14d | lightgbm | 39 | 4.91 % | -2% | 46% |

Model choice (14-day horizon): each series picks its model on the older half of the cutoffs and is scored on the newer half.

| Crop | Series | Picked a model over naive | Median skill where picked | Same models on held-out cutoffs | Still ≥ 5% held out |
|---|---|---|---|---|---|
| cotton | 30 | 23 | +9.9% | -14.6% | 4 |
| soybean | 56 | 33 | +8.4% | -11.4% | 6 |
| tur | 39 | 31 | +14.2% | +5.0% | 16 |

Backtest: 24 rolling cutoffs, 14 days apart, per series.
Signals today: {'SELL': 121, 'HOLD': 4}.
Cleaning: raw_rows=276535, dropped_other_commodity=0, dropped_missing_or_zero=0, fixed_per_kg_units=12, dropped_out_of_range=6, fixed_min_max_swapped=1, dropped_duplicates=2231, dropped_outliers=1959, clean_rows=292617.
