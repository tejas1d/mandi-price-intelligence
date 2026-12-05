"""Forecasting models with one shared interface:

    model.fit(series)            # calendar-daily pd.Series of prices
    model.predict([7, 14])       # -> {h: (yhat, lo80, hi80)}

Baselines come first. A fancy model is only worth using if it beats them.
"""

import logging
import warnings

import numpy as np
import pandas as pd

Forecast = dict[int, tuple[float, float, float]]


def _band(series: pd.Series, h: int) -> tuple[float, float]:
    """10th/90th percentile of historical h-day log price changes (last 2 years)."""
    r = np.log(series).diff(h).dropna().iloc[-730:]
    if len(r) < 20:
        return -0.1, 0.1
    return float(r.quantile(0.10)), float(r.quantile(0.90))


class Naive:
    """Tomorrow's price = today's price. The baseline every model must beat."""
    name = "naive"

    def fit(self, series: pd.Series):
        self.s = series
        return self

    def _point(self) -> float:
        return float(self.s.iloc[-1])

    def predict(self, horizons) -> Forecast:
        y = self._point()
        out = {}
        for h in horizons:
            lo, hi = _band(self.s, h)
            out[h] = (y, y * np.exp(lo), y * np.exp(hi))
        return out


class MovingAverage(Naive):
    """Mean of the last 7 days: smooths day-to-day noise."""
    name = "moving_avg_7"

    def _point(self) -> float:
        return float(self.s.iloc[-7:].mean())


def make_features(s: pd.Series) -> pd.DataFrame:
    """Features at day t use only prices up to day t (no peeking ahead)."""
    lp = np.log(s)
    f = pd.DataFrame(index=s.index)
    for k in (1, 3, 7, 14, 28):
        f[f"ret_{k}"] = lp - lp.shift(k)
    # min_periods: on a calendar-daily index a seasonal market has NaN days, and a
    # strict 90-day window would be NaN for most of the year (see BUILD_LOG).
    f["vol_7"] = lp.diff().rolling(7, min_periods=4).std()
    f["vol_28"] = lp.diff().rolling(28, min_periods=14).std()
    f["dev_28"] = lp - lp.rolling(28, min_periods=14).mean()
    f["dev_90"] = lp - lp.rolling(90, min_periods=45).mean()
    doy = s.index.day_of_year
    f["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    f["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)
    return f


class LightGBM:
    """Gradient-boosted trees predicting the h-day log return (direct strategy:
    one model per horizon), plus 10 %/90 % quantile models for the band."""
    name = "lightgbm"

    def __init__(self, n_estimators: int = 200):
        self.n_estimators = n_estimators

    def fit(self, series: pd.Series):
        # Seasonal markets have gaps of weeks or months. On the gappy index,
        # shift(k) means "k rows" and a 14-day target could silently become a
        # 3-month one. On a calendar-daily index shift(k) is exactly k days;
        # rows whose window crosses a gap become NaN and drop out of training.
        self.s = series
        self.daily = series.asfreq("D")
        self.feats = make_features(self.daily)
        return self

    def _fit_predict(self, X, Y, x_new, **objective) -> float:
        # Native LightGBM API: avoids the scikit-learn dependency of LGBMRegressor.
        import lightgbm as lgb
        params = {"learning_rate": 0.03, "num_leaves": 15, "min_data_in_leaf": 20,
                  "bagging_fraction": 0.8, "bagging_freq": 1, "feature_fraction": 0.8,
                  "verbose": -1, "seed": 42, "objective": "regression", **objective}
        booster = lgb.train(params, lgb.Dataset(X, Y), num_boost_round=self.n_estimators)
        return float(booster.predict(x_new)[0])

    def predict(self, horizons) -> Forecast:
        lp = np.log(self.daily)
        last_x = self.feats.iloc[[-1]]
        last = float(self.s.iloc[-1])
        # No fallback just because some feature is NaN today: LightGBM handles
        # missing values natively. (The old "any NaN -> naive" rule silently turned
        # LightGBM into naive on 97 of 121 real series.)
        out = {}
        for h in horizons:
            y = (lp.shift(-h) - lp).rename("y")
            train = self.feats.join(y)
            train = train[train["y"].notna() & train["ret_1"].notna()]
            if len(train) < 60:
                out.update(Naive().fit(self.s).predict([h]))
                continue
            X, Y = train.drop(columns="y"), train["y"]
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                mid = self._fit_predict(X, Y, last_x)
                q = sorted(self._fit_predict(X, Y, last_x, objective="quantile", alpha=a)
                           for a in (0.1, 0.9))
            lo, hi = min(q[0], mid), max(q[1], mid)
            out[h] = (last * np.exp(mid), last * np.exp(lo), last * np.exp(hi))
        return out


class ProphetModel:
    """Meta's Prophet: trend + yearly seasonality (harvest cycles), on log prices."""
    name = "prophet"

    def fit(self, series: pd.Series):
        from prophet import Prophet
        logging.getLogger("cmdstanpy").setLevel(logging.ERROR)
        logging.getLogger("prophet").setLevel(logging.ERROR)
        self.s = series
        df = pd.DataFrame({"ds": series.index, "y": np.log(series.to_numpy())})
        self.m = Prophet(yearly_seasonality=True, weekly_seasonality=False,
                         daily_seasonality=False, changepoint_prior_scale=0.05,
                         interval_width=0.8)
        self.m.fit(df)
        return self

    def predict(self, horizons) -> Forecast:
        # Anchored: use Prophet's predicted *change* from today to t+h, applied to
        # today's actual price. Unanchored, Prophet forecasts the level of its
        # fitted curve: on real tur prices that sat ~20 % below the market after a
        # rally, at every backtest cutoff (BUILD_LOG 2026-12-05).
        last_day, last = self.s.index[-1], float(self.s.iloc[-1])
        days = [last_day] + [last_day + pd.Timedelta(days=h) for h in horizons]
        fc = self.m.predict(pd.DataFrame({"ds": days}))
        base = fc["yhat"].iloc[0]
        return {h: (last * float(np.exp(r.yhat - base)),
                    last * float(np.exp(r.yhat_lower - base)),
                    last * float(np.exp(r.yhat_upper - base)))
                for h, r in zip(horizons, fc.iloc[1:].itertuples())}


def prophet_available() -> bool:
    try:
        import prophet  # noqa: F401
        return True
    except Exception:
        return False
