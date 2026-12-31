| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |
|---|---|---|---|---|---|---|
| cotton | 7d | prophet | 9 | 3.15 % | -3% | 22% |
| cotton | 7d | naive | 30 | 3.41 % | +0% | 0% |
| cotton | 7d | lightgbm | 30 | 3.73 % | -8% | 23% |
| cotton | 7d | moving_avg_7 | 30 | 3.93 % | -11% | 20% |
| cotton | 14d | naive | 30 | 4.27 % | +0% | 0% |
| cotton | 14d | moving_avg_7 | 30 | 4.40 % | -3% | 43% |
| cotton | 14d | prophet | 9 | 4.74 % | -5% | 22% |
| cotton | 14d | lightgbm | 30 | 4.74 % | -8% | 17% |
| soybean | 7d | prophet | 9 | 4.48 % | -7% | 22% |
| soybean | 7d | naive | 56 | 4.88 % | +0% | 0% |
| soybean | 7d | lightgbm | 56 | 5.40 % | -14% | 16% |
| soybean | 7d | moving_avg_7 | 56 | 5.92 % | -24% | 14% |
| soybean | 14d | prophet | 9 | 6.13 % | +0% | 56% |
| soybean | 14d | naive | 56 | 6.99 % | +0% | 0% |
| soybean | 14d | lightgbm | 56 | 7.71 % | -12% | 23% |
| soybean | 14d | moving_avg_7 | 56 | 7.79 % | -13% | 18% |
| tur | 7d | prophet | 8 | 3.17 % | -2% | 50% |
| tur | 7d | naive | 46 | 3.53 % | +0% | 0% |
| tur | 7d | moving_avg_7 | 46 | 4.04 % | -16% | 20% |
| tur | 7d | lightgbm | 46 | 4.06 % | -13% | 13% |
| tur | 14d | naive | 46 | 4.39 % | +0% | 0% |
| tur | 14d | moving_avg_7 | 46 | 4.63 % | -7% | 28% |
| tur | 14d | lightgbm | 46 | 4.81 % | -12% | 28% |
| tur | 14d | prophet | 8 | 5.31 % | -20% | 0% |

Model choice (14-day horizon): each series picks its model on the older half of the cutoffs and is scored on the newer half.

| Crop | Series | Picked a model over naive | Median skill where picked | Same models on held-out cutoffs | Still ≥ 5% held out |
|---|---|---|---|---|---|
| cotton | 30 | 23 | +8.6% | -14.3% | 3 |
| soybean | 56 | 28 | +7.1% | -6.2% | 8 |
| tur | 46 | 34 | +12.5% | -10.8% | 11 |

Backtest: 24 rolling cutoffs, 14 days apart, per series.
Signals today: {'SELL': 123, 'HOLD': 9}.
Cleaning: raw_rows=277431, dropped_other_commodity=0, dropped_missing_or_zero=0, fixed_per_kg_units=12, dropped_out_of_range=6, fixed_min_max_swapped=1, dropped_duplicates=2231, dropped_outliers=1964, clean_rows=293533.
