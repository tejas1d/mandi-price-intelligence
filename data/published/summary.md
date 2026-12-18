| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |
|---|---|---|---|---|---|---|
| cotton | 7d | prophet | 9 | 2.89 % | -13% | 11% |
| cotton | 7d | naive | 30 | 3.09 % | +0% | 0% |
| cotton | 7d | lightgbm | 30 | 3.29 % | -10% | 23% |
| cotton | 7d | moving_avg_7 | 30 | 3.71 % | -7% | 27% |
| cotton | 14d | naive | 30 | 4.46 % | +0% | 0% |
| cotton | 14d | lightgbm | 30 | 4.75 % | -5% | 33% |
| cotton | 14d | moving_avg_7 | 30 | 4.79 % | -3% | 43% |
| cotton | 14d | prophet | 9 | 5.14 % | -10% | 0% |
| soybean | 7d | prophet | 9 | 4.86 % | -5% | 11% |
| soybean | 7d | naive | 56 | 5.24 % | +0% | 0% |
| soybean | 7d | lightgbm | 56 | 5.72 % | -16% | 23% |
| soybean | 7d | moving_avg_7 | 56 | 6.29 % | -20% | 12% |
| soybean | 14d | prophet | 9 | 7.43 % | -1% | 44% |
| soybean | 14d | naive | 56 | 8.17 % | +0% | 0% |
| soybean | 14d | lightgbm | 56 | 8.76 % | -8% | 30% |
| soybean | 14d | moving_avg_7 | 56 | 8.88 % | -7% | 18% |
| tur | 7d | prophet | 7 | 3.10 % | -1% | 29% |
| tur | 7d | naive | 40 | 3.49 % | +0% | 0% |
| tur | 7d | moving_avg_7 | 40 | 3.87 % | -13% | 18% |
| tur | 7d | lightgbm | 40 | 3.87 % | -8% | 30% |
| tur | 14d | naive | 40 | 4.75 % | +0% | 0% |
| tur | 14d | moving_avg_7 | 40 | 4.98 % | -5% | 28% |
| tur | 14d | lightgbm | 40 | 5.02 % | -4% | 42% |
| tur | 14d | prophet | 7 | 5.33 % | -15% | 0% |

Model choice (14-day horizon): each series picks its model on the older half of the cutoffs and is scored on the newer half.

| Crop | Series | Picked a model over naive | Median skill where picked | Same models on held-out cutoffs | Still ≥ 5% held out |
|---|---|---|---|---|---|
| cotton | 30 | 20 | +17.0% | -14.8% | 5 |
| soybean | 56 | 29 | +6.7% | -4.3% | 5 |
| tur | 40 | 29 | +13.6% | -3.4% | 8 |

Backtest: 24 rolling cutoffs, 14 days apart, per series.
Signals today: {'SELL': 124, 'HOLD': 2}.
Cleaning: raw_rows=276442, dropped_other_commodity=0, dropped_missing_or_zero=0, fixed_per_kg_units=12, dropped_out_of_range=6, fixed_min_max_swapped=1, dropped_duplicates=2231, dropped_outliers=1957, clean_rows=292524.
