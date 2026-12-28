| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |
|---|---|---|---|---|---|---|
| cotton | 7d | naive | 30 | 3.51 % | +0% | 0% |
| cotton | 7d | lightgbm | 30 | 3.95 % | -18% | 17% |
| cotton | 7d | prophet | 9 | 3.99 % | -7% | 22% |
| cotton | 7d | moving_avg_7 | 30 | 4.01 % | -18% | 23% |
| cotton | 14d | naive | 30 | 4.33 % | +0% | 0% |
| cotton | 14d | moving_avg_7 | 30 | 4.75 % | -10% | 27% |
| cotton | 14d | lightgbm | 30 | 4.76 % | -11% | 27% |
| cotton | 14d | prophet | 9 | 4.81 % | -3% | 33% |
| soybean | 7d | prophet | 9 | 5.26 % | -0% | 44% |
| soybean | 7d | naive | 56 | 5.36 % | +0% | 0% |
| soybean | 7d | lightgbm | 56 | 5.99 % | -12% | 11% |
| soybean | 7d | moving_avg_7 | 56 | 6.58 % | -24% | 20% |
| soybean | 14d | prophet | 9 | 6.47 % | -4% | 33% |
| soybean | 14d | naive | 56 | 7.22 % | +0% | 0% |
| soybean | 14d | lightgbm | 56 | 8.05 % | -13% | 21% |
| soybean | 14d | moving_avg_7 | 56 | 8.30 % | -18% | 20% |
| tur | 7d | naive | 45 | 3.86 % | +0% | 0% |
| tur | 7d | moving_avg_7 | 45 | 4.17 % | -8% | 38% |
| tur | 7d | lightgbm | 45 | 4.28 % | -11% | 22% |
| tur | 7d | prophet | 8 | 5.85 % | -18% | 0% |
| tur | 14d | naive | 45 | 4.73 % | +0% | 0% |
| tur | 14d | moving_avg_7 | 45 | 4.75 % | -1% | 42% |
| tur | 14d | lightgbm | 45 | 5.05 % | -8% | 36% |
| tur | 14d | prophet | 8 | 5.84 % | -32% | 0% |

Model choice (14-day horizon): each series picks its model on the older half of the cutoffs and is scored on the newer half.

| Crop | Series | Picked a model over naive | Median skill where picked | Same models on held-out cutoffs | Still ≥ 5% held out |
|---|---|---|---|---|---|
| cotton | 30 | 20 | +8.1% | -21.4% | 2 |
| soybean | 56 | 20 | +8.2% | -12.4% | 4 |
| tur | 45 | 28 | +10.0% | +1.2% | 12 |

Backtest: 24 rolling cutoffs, 14 days apart, per series.
Signals today: {'SELL': 127, 'HOLD': 4}.
Cleaning: raw_rows=277124, dropped_other_commodity=0, dropped_missing_or_zero=0, fixed_per_kg_units=12, dropped_out_of_range=6, fixed_min_max_swapped=1, dropped_duplicates=2231, dropped_outliers=1962, clean_rows=293225.
