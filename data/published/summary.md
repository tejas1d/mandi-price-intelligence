| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |
|---|---|---|---|---|---|---|
| cotton | 7d | prophet | 9 | 3.31 % | -7% | 11% |
| cotton | 7d | naive | 30 | 3.36 % | +0% | 0% |
| cotton | 7d | lightgbm | 30 | 3.64 % | -10% | 23% |
| cotton | 7d | moving_avg_7 | 30 | 3.99 % | -4% | 37% |
| cotton | 14d | naive | 30 | 4.94 % | +0% | 0% |
| cotton | 14d | prophet | 9 | 5.24 % | -5% | 22% |
| cotton | 14d | lightgbm | 30 | 5.25 % | -9% | 27% |
| cotton | 14d | moving_avg_7 | 30 | 5.25 % | -2% | 37% |
| soybean | 7d | prophet | 9 | 4.96 % | -1% | 33% |
| soybean | 7d | naive | 56 | 5.61 % | +0% | 0% |
| soybean | 7d | lightgbm | 56 | 6.09 % | -10% | 18% |
| soybean | 7d | moving_avg_7 | 56 | 6.37 % | -11% | 25% |
| soybean | 14d | prophet | 9 | 6.75 % | +0% | 56% |
| soybean | 14d | naive | 56 | 7.74 % | +0% | 0% |
| soybean | 14d | moving_avg_7 | 56 | 8.29 % | -7% | 29% |
| soybean | 14d | lightgbm | 56 | 8.38 % | -9% | 23% |
| tur | 7d | naive | 43 | 4.01 % | +0% | 0% |
| tur | 7d | moving_avg_7 | 43 | 4.20 % | -4% | 37% |
| tur | 7d | lightgbm | 43 | 4.29 % | -6% | 40% |
| tur | 7d | prophet | 7 | 6.30 % | -15% | 0% |
| tur | 14d | moving_avg_7 | 43 | 4.94 % | +0% | 51% |
| tur | 14d | naive | 43 | 5.04 % | +0% | 0% |
| tur | 14d | lightgbm | 43 | 5.26 % | -1% | 44% |
| tur | 14d | prophet | 7 | 6.59 % | -14% | 0% |

Model choice (14-day horizon): each series picks its model on the older half of the cutoffs and is scored on the newer half.

| Crop | Series | Picked a model over naive | Median skill where picked | Same models on held-out cutoffs | Still ≥ 5% held out |
|---|---|---|---|---|---|
| cotton | 30 | 20 | +8.8% | -10.7% | 7 |
| soybean | 56 | 26 | +8.6% | -8.8% | 9 |
| tur | 43 | 26 | +13.7% | +3.2% | 12 |

Backtest: 24 rolling cutoffs, 14 days apart, per series.
Signals today: {'SELL': 123, 'HOLD': 6}.
Cleaning: raw_rows=276811, dropped_other_commodity=0, dropped_missing_or_zero=0, fixed_per_kg_units=12, dropped_out_of_range=6, fixed_min_max_swapped=1, dropped_duplicates=2231, dropped_outliers=1959, clean_rows=292900.
