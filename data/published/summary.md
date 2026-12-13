| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |
|---|---|---|---|---|---|---|
| cotton | 7d | naive | 30 | 3.66 % | +0% | 0% |
| cotton | 7d | lightgbm | 30 | 4.04 % | -15% | 23% |
| cotton | 7d | moving_avg_7 | 30 | 4.49 % | -27% | 17% |
| cotton | 7d | prophet | 9 | 4.50 % | -1% | 0% |
| cotton | 14d | naive | 30 | 4.71 % | +0% | 0% |
| cotton | 14d | lightgbm | 30 | 5.12 % | -16% | 33% |
| cotton | 14d | moving_avg_7 | 30 | 5.37 % | -14% | 17% |
| cotton | 14d | prophet | 9 | 5.42 % | -1% | 22% |
| soybean | 7d | prophet | 9 | 5.27 % | -2% | 33% |
| soybean | 7d | naive | 56 | 6.12 % | +0% | 0% |
| soybean | 7d | lightgbm | 56 | 6.62 % | -15% | 16% |
| soybean | 7d | moving_avg_7 | 56 | 7.07 % | -15% | 18% |
| soybean | 14d | prophet | 9 | 6.57 % | +1% | 56% |
| soybean | 14d | naive | 56 | 8.08 % | +0% | 0% |
| soybean | 14d | lightgbm | 56 | 8.75 % | -12% | 25% |
| soybean | 14d | moving_avg_7 | 56 | 9.02 % | -15% | 18% |
| tur | 7d | prophet | 6 | 3.55 % | -8% | 0% |
| tur | 7d | naive | 34 | 3.73 % | +0% | 0% |
| tur | 7d | lightgbm | 34 | 4.00 % | -10% | 26% |
| tur | 7d | moving_avg_7 | 34 | 4.13 % | -15% | 21% |
| tur | 14d | naive | 35 | 5.11 % | +0% | 0% |
| tur | 14d | moving_avg_7 | 35 | 5.41 % | -10% | 26% |
| tur | 14d | lightgbm | 35 | 5.50 % | -7% | 40% |
| tur | 14d | prophet | 6 | 5.69 % | -15% | 17% |

Model choice (14-day horizon): each series picks its model on the older half of the cutoffs and is scored on the newer half.

| Crop | Series | Picked a model over naive | Median skill where picked | Same models on held-out cutoffs | Still ≥ 5% held out |
|---|---|---|---|---|---|
| cotton | 30 | 23 | +12.9% | -40.3% | 2 |
| soybean | 56 | 25 | +4.5% | +0.0% | 9 |
| tur | 35 | 22 | +14.5% | -7.3% | 5 |

Backtest: 24 rolling cutoffs, 14 days apart, per series.
Signals today: {'SELL': 116, 'HOLD': 5}.
Cleaning: raw_rows=276058, dropped_other_commodity=0, dropped_missing_or_zero=0, fixed_per_kg_units=12, dropped_out_of_range=6, fixed_min_max_swapped=1, dropped_duplicates=2231, dropped_outliers=1957, clean_rows=292130.
