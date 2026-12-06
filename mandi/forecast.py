"""Backtest every model on every eligible series, forecast with all of them,
and turn the best *proven* model's forecast into a SELL / HOLD signal."""

import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from . import config
from .backtest import run_backtest, summarize_split
from .clean import daily_series, eligible_series
from .models import LightGBM, MovingAverage, Naive, ProphetModel, prophet_available


def decide(last_price: float, forecast_price: float, best_model: str,
           skill: float) -> tuple[str, str]:
    """The sell/hold rule. Deliberately conservative: HOLD needs BOTH a proven
    model (beats naive on backtests it was not chosen on) AND an expected rise
    bigger than the cost of holding the crop for two weeks."""
    change = forecast_price / last_price - 1
    if best_model == "naive" or skill <= 0:
        return "SELL", ("No model beat 'price stays the same' on recent backtests, so "
                        "there is no reliable reason to wait.")
    if skill < config.MIN_SKILL:
        return "SELL", (f"Best model ({best_model}) was only {skill:.2%} more accurate "
                        f"than 'price stays the same' (needs {config.MIN_SKILL:.1%}), "
                        "too weak to justify waiting.")
    pct = f"{change:+.1%}"
    edge = (f"{best_model} was {skill:.1%} more accurate than naive on recent "
            "backtests it was not chosen on")
    if change >= config.HOLD_THRESHOLD:
        return "HOLD", f"{pct} expected in {config.SIGNAL_HORIZON} days; {edge}."
    if change <= -config.HOLD_THRESHOLD:
        return "SELL", f"{pct} expected in {config.SIGNAL_HORIZON} days; {edge}."
    return "SELL", (f"{pct} expected: smaller than the ~{config.HOLD_THRESHOLD:.0%} "
                    f"cost of holding for {config.SIGNAL_HORIZON} days.")


def choose_model(summary: pd.DataFrame, horizon: int) -> tuple[pd.Series | None, float]:
    """Pick the model with the lowest error on the OLDER half of the backtest;
    return it with its skill on the NEWER half, which the choice never saw.
    No held-out score (too little history) counts as no proven skill."""
    cand = summary[summary["horizon"] == horizon]
    if cand.empty:
        return None, 0.0
    best = cand.loc[cand["mae_select"].fillna(cand["mae"]).idxmin()]
    honest = best["skill_test"]
    return best, (0.0 if pd.isna(honest) else float(honest))


def model_factories(use_prophet: bool) -> dict:
    f = {"naive": Naive, "moving_avg_7": MovingAverage, "lightgbm": LightGBM}
    if use_prophet:
        f["prophet"] = ProphetModel
    return f


def _model_one(job: tuple) -> tuple[list[dict], pd.DataFrame, dict | None]:
    """Backtest + forecast + signal for ONE series. Independent of every other
    series, so run() can farm these out to separate processes."""
    crop, market, district, s, prophet_here, verbose = job
    factories = model_factories(prophet_here)
    if verbose:
        print(f"  {crop:8s} {market:22s} {len(s):5d} days, models={list(factories)}",
              flush=True)

    summary = summarize_split(run_backtest(s, factories))
    summary.insert(0, "crop", crop)
    summary.insert(1, "market", market)

    forecasts = []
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

    # Picked on the older half of the backtest, judged on the newer half
    # (see backtest.split_cutoffs: the winner's curse).
    h = config.SIGNAL_HORIZON
    best, honest = choose_model(summary, h)
    if best is None:
        return forecasts, summary, None
    fc = [f for f in forecasts if f["model"] == best["model"] and f["horizon"] == h]
    if not fc:
        return forecasts, summary, None
    signal, reason = decide(last_price, fc[0]["yhat"], best["model"], honest)
    return forecasts, summary, {
        "crop": crop, "market": market, "district": district, "as_of": last_date,
        "last_price": last_price, "horizon": h, "best_model": best["model"],
        "forecast_price": fc[0]["yhat"], "expected_change": fc[0]["yhat"] / last_price - 1,
        "skill": honest, "skill_select": float(best["skill_select"])
        if pd.notna(best["skill_select"]) else float("nan"),
        "mape": float(best["mape"]),
        "signal": signal, "reason": reason}


def _worker_init() -> None:
    # One process per core already: stop each LightGBM fit from also spawning a
    # thread per core (16 x 16 threads would thrash).
    os.environ["OMP_NUM_THREADS"] = "1"


def run(clean: pd.DataFrame, use_prophet: bool | None = None, verbose: bool = True,
        n_jobs: int | None = None):
    """Returns (forecasts, backtest_summary, signals) DataFrames.

    Series are modelled in parallel processes (n_jobs, default config.N_JOBS);
    n_jobs=1 runs in this process. Results come back in the same order either way.
    """
    if use_prophet is None:
        use_prophet = config.USE_PROPHET and prophet_available()
    n_jobs = n_jobs or config.N_JOBS
    districts = clean.drop_duplicates(["crop", "market"]).set_index(
        ["crop", "market"])["district"]

    jobs = []
    for crop, market in eligible_series(clean):
        s = daily_series(clean, crop, market)
        s = s[s.index > s.index[-1] - pd.DateOffset(years=config.MODEL_HISTORY_YEARS)]
        district = districts.get((crop, market), "")
        # Prophet is slow: only run it where it matters most (home district + region).
        prophet_here = use_prophet and district in (config.HOME_DISTRICT, "All")
        jobs.append((crop, market, district, s, prophet_here, verbose))

    if n_jobs == 1 or len(jobs) <= 1:
        results = [_model_one(j) for j in jobs]
    else:
        # "spawn" (fresh interpreter) on every OS, never "fork": a forked child
        # inherits LightGBM's OpenMP thread pool from the parent in a half-locked
        # state and can wait forever. Linux defaults to fork; this hung CI for
        # 6 h per run while Windows (always spawn) passed.
        with ProcessPoolExecutor(max_workers=min(n_jobs, len(jobs)),
                                 mp_context=multiprocessing.get_context("spawn"),
                                 initializer=_worker_init) as pool:
            results = list(pool.map(_model_one, jobs))

    forecasts = [f for fc, _, _ in results for f in fc]
    summaries = [sm for _, sm, _ in results]
    signals = [sig for _, _, sig in results if sig]
    return (pd.DataFrame(forecasts),
            pd.concat(summaries, ignore_index=True) if summaries else pd.DataFrame(),
            pd.DataFrame(signals))
