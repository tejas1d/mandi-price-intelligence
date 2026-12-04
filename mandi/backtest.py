"""Rolling-origin backtesting (time-series cross-validation).

Random train/test splits are wrong for time series: they let the model train on
the future. Instead we pretend to stand at several past dates ("cutoffs"),
train only on data up to each cutoff, forecast h days ahead, and compare with
what really happened:

    history .......... cutoff1 | -> h days -> actual
    history ................. cutoff2 | -> h days -> actual
    ...
"""

from typing import Callable

import numpy as np
import pandas as pd

from . import config


def make_cutoffs(series: pd.Series, horizons, folds: int, step: int,
                 min_train: int = 120) -> list[pd.Timestamp]:
    last = series.index[-1] - pd.Timedelta(days=max(horizons))
    cutoffs = [last - pd.Timedelta(days=step * i) for i in range(folds)]
    first_ok = series.index[0] + pd.Timedelta(days=min_train)
    return sorted(c for c in cutoffs if c >= first_ok)


def run_backtest(series: pd.Series, factories: dict[str, Callable], horizons=None,
                 folds: int | None = None, step: int | None = None) -> pd.DataFrame:
    horizons = horizons or config.HORIZONS
    folds = folds or config.BACKTEST_FOLDS
    step = step or config.BACKTEST_STEP_DAYS
    rows = []
    for cutoff in make_cutoffs(series, horizons, folds, step):
        train = series[series.index <= cutoff]          # nothing after the cutoff
        for name, factory in factories.items():
            try:
                pred = factory().fit(train).predict(horizons)
            except Exception as e:  # one broken fit shouldn't kill the run
                print(f"    {name} failed at {cutoff.date()}: {e}")
                continue
            for h in horizons:
                target = cutoff + pd.Timedelta(days=h)
                if target not in series.index:
                    continue
                yhat, lo, hi = pred[h]
                rows.append({"model": name, "horizon": h, "cutoff": cutoff,
                             "yhat": yhat, "lo": lo, "hi": hi,
                             "actual": float(series[target])})
    return pd.DataFrame(rows)


def summarize(bt: pd.DataFrame) -> pd.DataFrame:
    """MAE, MAPE, 80 % interval coverage, and skill vs the naive baseline."""
    if bt.empty:
        return pd.DataFrame(columns=["model", "horizon", "mae", "mape", "coverage",
                                     "n", "skill"])
    bt = bt.assign(abs_err=(bt["yhat"] - bt["actual"]).abs(),
                   inside=(bt["actual"] >= bt["lo"]) & (bt["actual"] <= bt["hi"]))
    s = (bt.groupby(["model", "horizon"])
           .agg(mae=("abs_err", "mean"),
                mape=("abs_err", lambda e: float(np.mean(e / bt.loc[e.index, "actual"]) * 100)),
                coverage=("inside", "mean"),
                n=("abs_err", "size"))
           .reset_index())
    naive = s[s["model"] == "naive"].set_index("horizon")["mae"]
    s["skill"] = 1 - s["mae"] / s["horizon"].map(naive)
    return s
