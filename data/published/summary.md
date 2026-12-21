| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |
|---|---|---|---|---|---|---|
| cotton | 7d | prophet | 9 | 2.64 % | -12% | 22% |
| cotton | 7d | naive | 30 | 3.00 % | +0% | 0% |
| cotton | 7d | lightgbm | 30 | 3.11 % | -10% | 20% |
| cotton | 7d | moving_avg_7 | 30 | 3.59 % | -24% | 27% |
| cotton | 14d | naive | 30 | 4.72 % | +0% | 0% |
| cotton | 14d | moving_avg_7 | 30 | 5.00 % | -3% | 27% |
| cotton | 14d | lightgbm | 30 | 5.04 % | -9% | 27% |
| cotton | 14d | prophet | 9 | 5.44 % | -12% | 0% |
| soybean | 7d | prophet | 9 | 4.80 % | -5% | 11% |
| soybean | 7d | naive | 56 | 5.46 % | +0% | 0% |
| soybean | 7d | lightgbm | 56 | 5.88 % | -12% | 20% |
| soybean | 7d | moving_avg_7 | 56 | 6.20 % | -16% | 25% |
| soybean | 14d | prophet | 9 | 7.49 % | -7% | 22% |
| soybean | 14d | naive | 56 | 8.17 % | +0% | 0% |
| soybean | 14d | moving_avg_7 | 56 | 8.75 % | -7% | 27% |
| soybean | 14d | lightgbm | 56 | 8.76 % | -10% | 32% |
| tur | 7d | prophet | 6 | 3.58 % | -5% | 17% |
| tur | 7d | naive | 39 | 3.81 % | +0% | 0% |
| tur | 7d | moving_avg_7 | 39 | 4.05 % | -7% | 31% |
| tur | 7d | lightgbm | 39 | 4.14 % | -7% | 28% |
| tur | 14d | naive | 39 | 4.64 % | +0% | 0% |
| tur | 14d | moving_avg_7 | 39 | 4.66 % | -0% | 44% |
| tur | 14d | prophet | 6 | 4.76 % | -19% | 0% |
| tur | 14d | lightgbm | 39 | 4.90 % | -2% | 41% |

Model choice (14-day horizon): each series picks its model on the older half of the cutoffs and is scored on the newer half.

| Crop | Series | Picked a model over naive | Median skill where picked | Same models on held-out cutoffs | Still ≥ 5% held out |
|---|---|---|---|---|---|
| cotton | 30 | 21 | +8.2% | -13.4% | 5 |
| soybean | 56 | 33 | +9.6% | -4.4% | 7 |
| tur | 39 | 29 | +13.0% | +5.2% | 15 |

Backtest: 24 rolling cutoffs, 14 days apart, per series.
Signals today: {'SELL': 124, 'HOLD': 1}.
Cleaning: raw_rows=276624, dropped_other_commodity=0, dropped_missing_or_zero=0, fixed_per_kg_units=12, dropped_out_of_range=6, fixed_min_max_swapped=1, dropped_duplicates=2231, dropped_outliers=1959, clean_rows=292710.
