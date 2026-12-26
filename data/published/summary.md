| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |
|---|---|---|---|---|---|---|
| cotton | 7d | naive | 30 | 3.27 % | +0% | 0% |
| cotton | 7d | prophet | 9 | 3.62 % | -7% | 33% |
| cotton | 7d | lightgbm | 30 | 3.65 % | -17% | 10% |
| cotton | 7d | moving_avg_7 | 30 | 3.84 % | -16% | 27% |
| cotton | 14d | naive | 30 | 4.48 % | +0% | 0% |
| cotton | 14d | lightgbm | 30 | 4.94 % | -10% | 30% |
| cotton | 14d | moving_avg_7 | 30 | 4.96 % | -8% | 27% |
| cotton | 14d | prophet | 9 | 5.10 % | -6% | 33% |
| soybean | 7d | prophet | 9 | 5.03 % | -3% | 33% |
| soybean | 7d | naive | 56 | 5.63 % | +0% | 0% |
| soybean | 7d | lightgbm | 56 | 6.27 % | -12% | 14% |
| soybean | 7d | moving_avg_7 | 56 | 6.71 % | -19% | 21% |
| soybean | 14d | prophet | 9 | 6.43 % | +2% | 56% |
| soybean | 14d | naive | 56 | 7.37 % | +0% | 0% |
| soybean | 14d | lightgbm | 56 | 8.12 % | -10% | 21% |
| soybean | 14d | moving_avg_7 | 56 | 8.21 % | -12% | 21% |
| tur | 7d | naive | 45 | 3.90 % | +0% | 0% |
| tur | 7d | moving_avg_7 | 45 | 4.26 % | -9% | 31% |
| tur | 7d | lightgbm | 45 | 4.33 % | -11% | 24% |
| tur | 7d | prophet | 8 | 5.77 % | -29% | 0% |
| tur | 14d | naive | 45 | 4.62 % | +0% | 0% |
| tur | 14d | moving_avg_7 | 45 | 4.70 % | -4% | 33% |
| tur | 14d | lightgbm | 45 | 4.91 % | -4% | 40% |
| tur | 14d | prophet | 8 | 5.76 % | -24% | 0% |

Model choice (14-day horizon): each series picks its model on the older half of the cutoffs and is scored on the newer half.

| Crop | Series | Picked a model over naive | Median skill where picked | Same models on held-out cutoffs | Still ≥ 5% held out |
|---|---|---|---|---|---|
| cotton | 30 | 23 | +9.4% | -19.0% | 3 |
| soybean | 56 | 24 | +7.0% | -14.5% | 3 |
| tur | 45 | 28 | +11.4% | -1.4% | 11 |

Backtest: 24 rolling cutoffs, 14 days apart, per series.
Signals today: {'SELL': 128, 'HOLD': 3}.
Cleaning: raw_rows=277034, dropped_other_commodity=0, dropped_missing_or_zero=0, fixed_per_kg_units=12, dropped_out_of_range=6, fixed_min_max_swapped=1, dropped_duplicates=2231, dropped_outliers=1961, clean_rows=293130.
