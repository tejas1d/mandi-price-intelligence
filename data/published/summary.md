| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |
|---|---|---|---|---|---|---|
| cotton | 7d | naive | 30 | 3.91 % | +0% | 0% |
| cotton | 7d | prophet | 9 | 3.99 % | -2% | 44% |
| cotton | 7d | moving_avg_7 | 30 | 4.04 % | +0% | 50% |
| cotton | 7d | lightgbm | 30 | 4.13 % | -9% | 23% |
| cotton | 14d | naive | 30 | 4.92 % | +0% | 0% |
| cotton | 14d | moving_avg_7 | 30 | 5.05 % | -2% | 40% |
| cotton | 14d | prophet | 9 | 5.29 % | -1% | 44% |
| cotton | 14d | lightgbm | 30 | 5.35 % | -9% | 27% |
| soybean | 7d | prophet | 9 | 5.35 % | -4% | 44% |
| soybean | 7d | naive | 56 | 5.66 % | +0% | 0% |
| soybean | 7d | lightgbm | 56 | 6.26 % | -10% | 16% |
| soybean | 7d | moving_avg_7 | 56 | 6.57 % | -13% | 20% |
| soybean | 14d | prophet | 9 | 6.79 % | -6% | 33% |
| soybean | 14d | naive | 56 | 7.56 % | +0% | 0% |
| soybean | 14d | moving_avg_7 | 56 | 8.24 % | -10% | 16% |
| soybean | 14d | lightgbm | 56 | 8.29 % | -11% | 21% |
| tur | 7d | naive | 45 | 3.91 % | +0% | 0% |
| tur | 7d | moving_avg_7 | 45 | 4.21 % | -7% | 31% |
| tur | 7d | lightgbm | 45 | 4.29 % | -7% | 33% |
| tur | 7d | prophet | 8 | 5.79 % | -38% | 12% |
| tur | 14d | naive | 45 | 4.68 % | +0% | 0% |
| tur | 14d | moving_avg_7 | 45 | 4.73 % | -2% | 36% |
| tur | 14d | lightgbm | 45 | 5.01 % | -5% | 42% |
| tur | 14d | prophet | 8 | 5.99 % | -30% | 0% |

Model choice (14-day horizon): each series picks its model on the older half of the cutoffs and is scored on the newer half.

| Crop | Series | Picked a model over naive | Median skill where picked | Same models on held-out cutoffs | Still ≥ 5% held out |
|---|---|---|---|---|---|
| cotton | 30 | 19 | +6.0% | -13.0% | 3 |
| soybean | 56 | 27 | +5.9% | -13.6% | 4 |
| tur | 45 | 27 | +13.4% | +1.0% | 11 |

Backtest: 24 rolling cutoffs, 14 days apart, per series.
Signals today: {'SELL': 126, 'HOLD': 5}.
Cleaning: raw_rows=276900, dropped_other_commodity=0, dropped_missing_or_zero=0, fixed_per_kg_units=12, dropped_out_of_range=6, fixed_min_max_swapped=1, dropped_duplicates=2231, dropped_outliers=1961, clean_rows=292990.
