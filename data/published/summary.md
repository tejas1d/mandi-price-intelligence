| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |
|---|---|---|---|---|---|---|
| cotton | 7d | prophet | 9 | 3.34 % | -2% | 33% |
| cotton | 7d | naive | 30 | 3.66 % | +0% | 0% |
| cotton | 7d | lightgbm | 30 | 3.96 % | -7% | 27% |
| cotton | 7d | moving_avg_7 | 30 | 4.16 % | -11% | 17% |
| cotton | 14d | naive | 30 | 4.53 % | +0% | 0% |
| cotton | 14d | prophet | 9 | 4.66 % | -7% | 33% |
| cotton | 14d | moving_avg_7 | 30 | 4.69 % | -5% | 33% |
| cotton | 14d | lightgbm | 30 | 4.93 % | -8% | 17% |
| soybean | 7d | prophet | 9 | 4.34 % | -3% | 44% |
| soybean | 7d | naive | 56 | 4.76 % | +0% | 0% |
| soybean | 7d | lightgbm | 56 | 5.33 % | -14% | 7% |
| soybean | 7d | moving_avg_7 | 56 | 5.94 % | -27% | 16% |
| soybean | 14d | prophet | 9 | 6.32 % | +1% | 67% |
| soybean | 14d | naive | 56 | 7.02 % | +0% | 0% |
| soybean | 14d | lightgbm | 56 | 7.73 % | -12% | 23% |
| soybean | 14d | moving_avg_7 | 56 | 7.84 % | -13% | 21% |
| tur | 7d | prophet | 8 | 3.47 % | -9% | 38% |
| tur | 7d | naive | 46 | 3.61 % | +0% | 0% |
| tur | 7d | lightgbm | 46 | 4.03 % | -11% | 17% |
| tur | 7d | moving_avg_7 | 46 | 4.16 % | -13% | 15% |
| tur | 14d | naive | 46 | 4.43 % | +0% | 0% |
| tur | 14d | moving_avg_7 | 46 | 4.67 % | -5% | 26% |
| tur | 14d | lightgbm | 46 | 4.74 % | -6% | 33% |
| tur | 14d | prophet | 8 | 5.46 % | -22% | 0% |

Model choice (14-day horizon): each series picks its model on the older half of the cutoffs and is scored on the newer half.

| Crop | Series | Picked a model over naive | Median skill where picked | Same models on held-out cutoffs | Still ≥ 5% held out |
|---|---|---|---|---|---|
| cotton | 30 | 22 | +9.5% | -10.1% | 6 |
| soybean | 56 | 27 | +6.8% | -6.2% | 10 |
| tur | 46 | 28 | +13.0% | -5.1% | 10 |

Backtest: 24 rolling cutoffs, 14 days apart, per series.
Signals today: {'SELL': 126, 'HOLD': 6}.
Cleaning: raw_rows=277327, dropped_other_commodity=0, dropped_missing_or_zero=0, fixed_per_kg_units=12, dropped_out_of_range=6, fixed_min_max_swapped=1, dropped_duplicates=2231, dropped_outliers=1964, clean_rows=293429.
