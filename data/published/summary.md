| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |
|---|---|---|---|---|---|---|
| cotton | 7d | prophet | 9 | 3.12 % | +2% | 56% |
| cotton | 7d | naive | 30 | 3.45 % | +0% | 0% |
| cotton | 7d | lightgbm | 30 | 3.69 % | -7% | 23% |
| cotton | 7d | moving_avg_7 | 30 | 4.13 % | -19% | 7% |
| cotton | 14d | naive | 30 | 4.28 % | +0% | 0% |
| cotton | 14d | prophet | 9 | 4.36 % | -7% | 22% |
| cotton | 14d | lightgbm | 30 | 4.64 % | -8% | 27% |
| cotton | 14d | moving_avg_7 | 30 | 4.78 % | -11% | 17% |
| soybean | 7d | prophet | 9 | 4.76 % | -2% | 33% |
| soybean | 7d | naive | 56 | 5.14 % | +0% | 0% |
| soybean | 7d | lightgbm | 56 | 5.74 % | -13% | 7% |
| soybean | 7d | moving_avg_7 | 56 | 6.21 % | -23% | 20% |
| soybean | 14d | prophet | 9 | 6.32 % | +1% | 56% |
| soybean | 14d | naive | 56 | 7.27 % | +0% | 0% |
| soybean | 14d | lightgbm | 56 | 8.13 % | -16% | 21% |
| soybean | 14d | moving_avg_7 | 56 | 8.22 % | -14% | 16% |
| tur | 7d | naive | 45 | 3.73 % | +0% | 0% |
| tur | 7d | prophet | 8 | 3.73 % | -13% | 12% |
| tur | 7d | lightgbm | 45 | 4.17 % | -11% | 20% |
| tur | 7d | moving_avg_7 | 45 | 4.22 % | -12% | 22% |
| tur | 14d | naive | 45 | 4.51 % | +0% | 0% |
| tur | 14d | prophet | 8 | 4.65 % | -28% | 0% |
| tur | 14d | moving_avg_7 | 45 | 4.75 % | -8% | 31% |
| tur | 14d | lightgbm | 45 | 4.88 % | -8% | 31% |

Model choice (14-day horizon): each series picks its model on the older half of the cutoffs and is scored on the newer half.

| Crop | Series | Picked a model over naive | Median skill where picked | Same models on held-out cutoffs | Still ≥ 5% held out |
|---|---|---|---|---|---|
| cotton | 30 | 21 | +13.7% | -11.4% | 4 |
| soybean | 56 | 23 | +8.2% | -19.0% | 5 |
| tur | 45 | 26 | +10.0% | -4.0% | 10 |

Backtest: 24 rolling cutoffs, 14 days apart, per series.
Signals today: {'SELL': 127, 'HOLD': 4}.
Cleaning: raw_rows=277210, dropped_other_commodity=0, dropped_missing_or_zero=0, fixed_per_kg_units=12, dropped_out_of_range=6, fixed_min_max_swapped=1, dropped_duplicates=2231, dropped_outliers=1963, clean_rows=293312.
