| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |
|---|---|---|---|---|---|---|
| cotton | 7d | naive | 30 | 3.61 % | +0% | 0% |
| cotton | 7d | lightgbm | 30 | 3.91 % | -13% | 23% |
| cotton | 7d | moving_avg_7 | 30 | 4.23 % | -15% | 30% |
| cotton | 7d | prophet | 9 | 4.28 % | -5% | 22% |
| cotton | 14d | naive | 30 | 5.00 % | +0% | 0% |
| cotton | 14d | lightgbm | 30 | 5.37 % | -15% | 30% |
| cotton | 14d | moving_avg_7 | 30 | 5.51 % | -7% | 23% |
| cotton | 14d | prophet | 9 | 5.66 % | -7% | 22% |
| soybean | 7d | prophet | 9 | 5.55 % | +0% | 56% |
| soybean | 7d | naive | 56 | 6.06 % | +0% | 0% |
| soybean | 7d | lightgbm | 56 | 6.50 % | -11% | 20% |
| soybean | 7d | moving_avg_7 | 56 | 6.97 % | -13% | 25% |
| soybean | 14d | prophet | 9 | 7.00 % | +1% | 56% |
| soybean | 14d | naive | 56 | 8.25 % | +0% | 0% |
| soybean | 14d | moving_avg_7 | 56 | 8.86 % | -10% | 25% |
| soybean | 14d | lightgbm | 56 | 8.86 % | -12% | 27% |
| tur | 7d | prophet | 6 | 3.24 % | -7% | 0% |
| tur | 7d | naive | 34 | 3.86 % | +0% | 0% |
| tur | 7d | lightgbm | 34 | 4.14 % | -6% | 38% |
| tur | 7d | moving_avg_7 | 34 | 4.20 % | -13% | 29% |
| tur | 14d | naive | 35 | 5.15 % | +0% | 0% |
| tur | 14d | lightgbm | 35 | 5.48 % | -6% | 40% |
| tur | 14d | moving_avg_7 | 35 | 5.52 % | -13% | 26% |
| tur | 14d | prophet | 6 | 5.66 % | -20% | 0% |

Model choice (14-day horizon): each series picks its model on the older half of the cutoffs and is scored on the newer half.

| Crop | Series | Picked a model over naive | Median skill where picked | Same models on held-out cutoffs | Still ≥ 5% held out |
|---|---|---|---|---|---|
| cotton | 30 | 26 | +8.8% | -8.7% | 6 |
| soybean | 56 | 28 | +5.2% | -4.5% | 10 |
| tur | 35 | 17 | +12.0% | -6.9% | 5 |

Backtest: 24 rolling cutoffs, 14 days apart, per series.
Signals today: {'SELL': 114, 'HOLD': 7}.
Cleaning: raw_rows=275905, dropped_other_commodity=0, dropped_missing_or_zero=0, fixed_per_kg_units=12, dropped_out_of_range=6, fixed_min_max_swapped=1, dropped_duplicates=2231, dropped_outliers=1957, clean_rows=291973.
