| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |
|---|---|---|---|---|---|---|
| cotton | 7d | naive | 30 | 3.68 % | +0% | 0% |
| cotton | 7d | lightgbm | 30 | 4.07 % | -14% | 23% |
| cotton | 7d | moving_avg_7 | 30 | 4.38 % | -15% | 17% |
| cotton | 7d | prophet | 9 | 4.55 % | -5% | 0% |
| cotton | 14d | naive | 30 | 4.71 % | +0% | 0% |
| cotton | 14d | lightgbm | 30 | 5.13 % | -15% | 30% |
| cotton | 14d | moving_avg_7 | 30 | 5.31 % | -13% | 20% |
| cotton | 14d | prophet | 9 | 5.51 % | -1% | 22% |
| soybean | 7d | prophet | 9 | 5.53 % | -2% | 33% |
| soybean | 7d | naive | 56 | 6.10 % | +0% | 0% |
| soybean | 7d | lightgbm | 56 | 6.59 % | -14% | 16% |
| soybean | 7d | moving_avg_7 | 56 | 7.10 % | -15% | 18% |
| soybean | 14d | prophet | 9 | 6.79 % | -1% | 44% |
| soybean | 14d | naive | 56 | 8.10 % | +0% | 0% |
| soybean | 14d | lightgbm | 56 | 8.78 % | -13% | 25% |
| soybean | 14d | moving_avg_7 | 56 | 9.08 % | -15% | 16% |
| tur | 7d | naive | 34 | 3.69 % | +0% | 0% |
| tur | 7d | prophet | 6 | 3.90 % | -11% | 0% |
| tur | 7d | lightgbm | 34 | 4.01 % | -12% | 18% |
| tur | 7d | moving_avg_7 | 34 | 4.07 % | -15% | 21% |
| tur | 14d | naive | 35 | 5.08 % | +0% | 0% |
| tur | 14d | moving_avg_7 | 35 | 5.42 % | -11% | 23% |
| tur | 14d | lightgbm | 35 | 5.52 % | -9% | 34% |
| tur | 14d | prophet | 6 | 5.81 % | -15% | 17% |

Model choice (14-day horizon): each series picks its model on the older half of the cutoffs and is scored on the newer half.

| Crop | Series | Picked a model over naive | Median skill where picked | Same models on held-out cutoffs | Still ≥ 5% held out |
|---|---|---|---|---|---|
| cotton | 30 | 22 | +11.3% | -39.2% | 2 |
| soybean | 56 | 26 | +5.6% | -0.7% | 9 |
| tur | 35 | 21 | +11.9% | -8.0% | 4 |

Backtest: 24 rolling cutoffs, 14 days apart, per series.
Signals today: {'SELL': 116, 'HOLD': 5}.
Cleaning: raw_rows=276073, dropped_other_commodity=0, dropped_missing_or_zero=0, fixed_per_kg_units=12, dropped_out_of_range=6, fixed_min_max_swapped=1, dropped_duplicates=2231, dropped_outliers=1957, clean_rows=292148.
