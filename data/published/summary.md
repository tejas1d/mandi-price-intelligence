| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |
|---|---|---|---|---|---|---|
| cotton | 7d | prophet | 9 | 2.56 % | -14% | 22% |
| cotton | 7d | naive | 30 | 3.01 % | +0% | 0% |
| cotton | 7d | lightgbm | 30 | 3.15 % | -10% | 17% |
| cotton | 7d | moving_avg_7 | 30 | 3.60 % | -19% | 23% |
| cotton | 14d | naive | 30 | 4.66 % | +0% | 0% |
| cotton | 14d | moving_avg_7 | 30 | 4.93 % | -3% | 30% |
| cotton | 14d | lightgbm | 30 | 4.97 % | -7% | 27% |
| cotton | 14d | prophet | 9 | 5.43 % | -12% | 0% |
| soybean | 7d | prophet | 9 | 4.59 % | -6% | 11% |
| soybean | 7d | naive | 56 | 5.37 % | +0% | 0% |
| soybean | 7d | lightgbm | 56 | 5.81 % | -12% | 20% |
| soybean | 7d | moving_avg_7 | 56 | 6.17 % | -18% | 20% |
| soybean | 14d | prophet | 9 | 7.45 % | -6% | 22% |
| soybean | 14d | naive | 56 | 8.11 % | +0% | 0% |
| soybean | 14d | lightgbm | 56 | 8.70 % | -11% | 32% |
| soybean | 14d | moving_avg_7 | 56 | 8.72 % | -8% | 23% |
| tur | 7d | prophet | 6 | 3.29 % | -5% | 0% |
| tur | 7d | naive | 39 | 3.77 % | +0% | 0% |
| tur | 7d | moving_avg_7 | 39 | 3.99 % | -7% | 31% |
| tur | 7d | lightgbm | 39 | 4.12 % | -7% | 28% |
| tur | 14d | prophet | 6 | 4.48 % | -19% | 0% |
| tur | 14d | naive | 39 | 4.66 % | +0% | 0% |
| tur | 14d | moving_avg_7 | 39 | 4.66 % | +0% | 49% |
| tur | 14d | lightgbm | 39 | 4.85 % | -1% | 44% |

Model choice (14-day horizon): each series picks its model on the older half of the cutoffs and is scored on the newer half.

| Crop | Series | Picked a model over naive | Median skill where picked | Same models on held-out cutoffs | Still ≥ 5% held out |
|---|---|---|---|---|---|
| cotton | 30 | 21 | +9.1% | -13.4% | 4 |
| soybean | 56 | 31 | +9.6% | -4.5% | 6 |
| tur | 39 | 29 | +12.9% | +5.2% | 16 |

Backtest: 24 rolling cutoffs, 14 days apart, per series.
Signals today: {'SELL': 124, 'HOLD': 1}.
Cleaning: raw_rows=276607, dropped_other_commodity=0, dropped_missing_or_zero=0, fixed_per_kg_units=12, dropped_out_of_range=6, fixed_min_max_swapped=1, dropped_duplicates=2231, dropped_outliers=1959, clean_rows=292691.
