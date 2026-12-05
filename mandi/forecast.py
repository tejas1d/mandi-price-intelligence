"""Backtest every model on every eligible series, forecast with all of them,
and turn the best *proven* model's forecast into a SELL / HOLD signal."""

import pandas as pd

from . import config
from .backtest import run_backtest, summarize
from .clean import daily_series, eligible_series
from .models import LightGBM, MovingAverage, Naive, ProphetModel, prophet_available


def decide(last_price: float, forecast_price: float, best_model: str,
           skill: float) -> tuple[str, str]:
    """The sell/hold rule. Deliberately conservative: HOLD needs BOTH a proven
    model (beats naive in backtests) AND an expected rise bigger than the cost
    of holding the crop for two weeks."""
    change = forecast_price / last_price - 1
    if best_model == "naive" or skill <= 0:
        return "SELL", ("No model beat 'price stays the same' in backtests, so there "
                        "is no reliable reason to wait.")
    if skill < config.MIN_SKILL:
        return "SELL", (f"Best model ({best_model}) was only {skill:.2%} more accurate "
                        f"than 'price stays the same' (needs {config.MIN_SKILL:.1%}), "
                        "too weak to justify waiting.")
    pct = f"{change:+.1%}"
    edge = f"{best_model} was {skill:.1%} more accurate than naive in backtests"
    if change >= config.HOLD_THRESHOLD:
        return "HOLD", f"{pct} expected in {config.SIGNAL_HORIZON} days; {edge}."
    if change <= -config.HOLD_THRESHOLD:
        return "SELL", f"{pct} expected in {config.SIGNAL_HORIZON} days; {edge}."
    return "SELL", (f"{pct} expected: smaller than the ~{config.HOLD_THRESHOLD:.0%} "
                    f"cost of holding for {config.SIGNAL_HORIZON} days.")


def model_factories(use_prophet: bool) -> dict:
    f = {"naive": Naive, "moving_avg_7": MovingAverage, "lightgbm": LightGBM}
    if use_prophet:
        f["prophet"] = ProphetModel
    return f


def run(clean: pd.DataFrame, use_prophet: bool | None = None, verbose: bool = True):
    """Returns (forecasts, backtest_summary, signals) DataFrames."""
    if use_prophet is None:
        use_prophet = config.USE_PROPHET and prophet_available()
    forecasts, summaries, signals = [], [], []
    districts = clean.drop_duplicates(["crop", "market"]).set_index(
        ["crop", "market"])["district"]

    for crop, market in eligible_series(clean):
        s = daily_series(clean, crop, market)
        s = s[s.index > s.index[-1] - pd.DateOffset(years=config.MODEL_HISTORY_YEARS)]
        district = districts.get((crop, market), "")
        # Prophet is slow: only run it where it matters most (home district + region).
        prophet_here = use_prophet and district in (config.HOME_DISTRICT, "All")
        factories = model_factories(prophet_here)
        if verbose:
            print(f"  {crop:8s} {market:22s} {len(s):5d} days, models={list(factories)}")

        summary = summarize(run_backtest(s, factories))
        summary.insert(0, "crop", crop)
        summary.insert(1, "market", market)
        summaries.append(summary)

        last_date, last_price = s.index[-1], float(s.iloc[-1])
        for name, factory in factories.items():
            try:
                pred = factory().fit(s).predict(config.HORIZONS)
            except Exception as e:
                print(f"    {name} final fit failed: {e}")
                continue
            for h, (yhat, lo, hi) in pred.items():
                forecasts.append({"crop": crop, "market": market, "model": name,
                                  "as_of": last_date, "horizon": h,
                                  "target_date": last_date + pd.Timedelta(days=h),
                                  "yhat": yhat, "lo": lo, "hi": hi})

        h = config.SIGNAL_HORIZON
        cand = summary[summary["horizon"] == h].sort_values("mae")
        if cand.empty:
            continue
        best = cand.iloc[0]
        fc = [f for f in forecasts if f["crop"] == crop and f["market"] == market
              and f["model"] == best["model"] and f["horizon"] == h]
        if not fc:
            continue
        signal, reason = decide(last_price, fc[0]["yhat"], best["model"],
                                float(best["skill"]))
        signals.append({"crop": crop, "market": market, "district": district,
                        "as_of": last_date, "last_price": last_price,
                        "horizon": h, "best_model": best["model"],
                        "forecast_price": fc[0]["yhat"],
                        "expected_change": fc[0]["yhat"] / last_price - 1,
                        "skill": float(best["skill"]), "mape": float(best["mape"]),
                        "signal": signal, "reason": reason})

    return (pd.DataFrame(forecasts),
            pd.concat(summaries, ignore_index=True) if summaries else pd.DataFrame(),
            pd.DataFrame(signals))
