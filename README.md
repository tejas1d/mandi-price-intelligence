# 🌾 Mandi Price Intelligence

[![tests](https://github.com/tejas1d/mandi-price-intelligence/actions/workflows/tests.yml/badge.svg)](https://github.com/tejas1d/mandi-price-intelligence/actions/workflows/tests.yml)

**Should a farmer near Wardha sell cotton, soybean or tur today, or hold for two weeks?**
This project collects daily government mandi prices, cleans them, forecasts 7 and 14 days ahead, checks honestly whether the forecasts beat a naive baseline, and turns them into a conservative **SELL / HOLD** signal. The results go to a Streamlit dashboard and a Telegram alert, and the whole pipeline runs every day on a scheduled task.

## The problem

Farmers in Vidarbha sell into volatile APMC mandis. Prices for cotton, soybean and tur move by hundreds of rupees per quintal in a few weeks, often with harvest-season dips. Holding produce costs money (storage, interest, weight loss), so "wait for a better price" is only worth it if the rise is likely and large enough. The government publishes daily prices (Agmarknet via data.gov.in), but the raw data is messy and nobody turns it into a simple decision.

## Architecture

```mermaid
flowchart LR
    A[data.gov.in API<br/>Agmarknet daily prices] -->|paging, retry + backoff,<br/>key redaction| B[ingest.py<br/>backfill / daily 7-day overlap]
    B -->|UPSERT on natural key<br/>idempotent| C[(SQLite<br/>raw_prices)]
    C --> D[clean.py<br/>names, units, ranges,<br/>outliers, daily median]
    D --> E[(prices_clean)]
    E --> F[backtest.py<br/>rolling-origin CV]
    F --> G[forecast.py<br/>naive · MA7 · LightGBM · Prophet]
    G --> H[(forecasts, backtest,<br/>signals)]
    H --> I[Streamlit dashboard]
    H --> J[Telegram alert]
    K[Windows Task Scheduler<br/>10:00 IST daily, PC in India] -.runs.-> B
    H -->|small CSVs, git push| L[data/published/]
```

| Stage | What it does | Key idea |
|---|---|---|
| **Extract** ([mandi/api.py](mandi/api.py), [mandi/ingest.py](mandi/ingest.py)) | Pages through the API for 6 Vidarbha districts (or imports website CSVs when the API is down); retries 429/5xx with exponential backoff; saves untouched responses to `data/raw/`. | Raw data is never edited, so cleaning can always be re-run. |
| **Load** ([mandi/db.py](mandi/db.py)) | `INSERT … ON CONFLICT DO UPDATE` on `(date, district, market, commodity, variety, grade)`. | Idempotency: re-running a day never duplicates rows. The daily job re-fetches 7 days to fill gaps left by outages. |
| **Transform** ([mandi/clean.py](mandi/clean.py)) | Merges name variants (`Arhar (Tur/Red Gram)(Whole)` vs `Arhar(Tur/Red Gram)(Whole)`; `APMC Amarawati` vs `Amarawati`, merged only when the two names never report on the same day), fixes prices typed per kg, repairs swapped min/max, drops implausible values and trailing-median outliers, then takes one median price per day and market plus a regional series. | The outlier filter only looks **backwards**, so no future information leaks into training data. |
| **Forecast** ([mandi/models.py](mandi/models.py), [mandi/backtest.py](mandi/backtest.py)) | Naive, 7-day moving average, LightGBM (lag, volatility and seasonality features; log-return target; quantile bands) and Prophet. | Rolling-origin backtest: 24 cutoffs, train only on the past, score MAE, MAPE, 80 % band coverage and **skill vs naive**. |
| **Decide** ([mandi/forecast.py](mandi/forecast.py)) | HOLD only if the best model beats naive by ≥ 5 % **and** expects a ≥ 3 % rise in 14 days; otherwise SELL. | A forecast without proven skill is not a reason to take a risk. |
| **Serve** ([app/dashboard.py](app/dashboard.py), [mandi/alerts.py](mandi/alerts.py)) | Price history with forecast bands, a backtest table, signals for all markets, a data-quality report; a Telegram message for Wardha. | |
| **Automate** ([scripts/run_daily.ps1](scripts/run_daily.ps1), [.github/workflows](.github/workflows)) | Task Scheduler runs fetch → transform → alert daily, then publishes small result CSVs to `data/published/` and pushes them. GitHub Actions runs pytest on every push; the pipeline workflow is a manual button. | GitHub's runners can't connect to data.gov.in (likely geo-blocked), so the schedule runs from India. A circuit breaker stops a run within minutes when the API is down. |

## Results

> **Status:** the pipeline is complete and tested, but data.gov.in returned HTTP 502 for every keyed request on 2026-12-04 (see [BUILD_LOG.md](BUILD_LOG.md)). Real-data results will go here after the first successful `backfill`.

**Pipeline check on synthetic data** (`python -m mandi.pipeline demo`): random-walk prices with seasonality and deliberately injected mess. *These are not real market results.* They only prove the stages work together:

| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |
|---|---|---|---|---|---|---|
| cotton | 7d | naive | 7 | 1.80 % | +0% | 0% |
| cotton | 7d | moving_avg_7 | 7 | 1.97 % | -10% | 0% |
| cotton | 7d | lightgbm | 7 | 2.04 % | -18% | 14% |
| cotton | 7d | prophet | 4 | 2.49 % | -38% | 0% |
| cotton | 14d | lightgbm | 7 | 2.60 % | +3% | 57% |
| cotton | 14d | naive | 7 | 2.61 % | +0% | 0% |
| cotton | 14d | moving_avg_7 | 7 | 2.79 % | -8% | 43% |
| cotton | 14d | prophet | 4 | 3.40 % | -32% | 0% |
| soybean | 7d | naive | 7 | 1.97 % | +0% | 0% |
| soybean | 7d | moving_avg_7 | 7 | 2.05 % | -6% | 29% |
| soybean | 7d | lightgbm | 7 | 2.16 % | -9% | 29% |
| soybean | 7d | prophet | 4 | 2.36 % | -23% | 0% |
| soybean | 14d | prophet | 4 | 2.74 % | -9% | 25% |
| soybean | 14d | naive | 7 | 2.76 % | +0% | 0% |
| soybean | 14d | lightgbm | 7 | 2.78 % | +1% | 57% |
| soybean | 14d | moving_avg_7 | 7 | 2.85 % | -6% | 43% |
| tur | 7d | naive | 7 | 2.25 % | +0% | 0% |
| tur | 7d | lightgbm | 7 | 2.29 % | -1% | 43% |
| tur | 7d | moving_avg_7 | 7 | 2.32 % | -1% | 43% |
| tur | 7d | prophet | 4 | 2.99 % | -39% | 0% |
| tur | 14d | naive | 7 | 2.53 % | +0% | 0% |
| tur | 14d | moving_avg_7 | 7 | 2.54 % | -3% | 29% |
| tur | 14d | lightgbm | 7 | 2.84 % | -10% | 14% |
| tur | 14d | prophet | 4 | 3.77 % | -53% | 0% |

Backtest: 24 rolling cutoffs, 14 days apart, per series.
Signals today: {'SELL': 21}.
Cleaning: raw_rows=12435, dropped_other_commodity=0, dropped_missing_or_zero=0, fixed_per_kg_units=37, dropped_out_of_range=35, fixed_min_max_swapped=34, dropped_duplicates=0, dropped_outliers=0, clean_rows=14755.

**What this shows:** the synthetic prices are mostly a random walk, so the naive forecast is close to optimal, and the backtest correctly refuses to credit any model with skill (median skill ≈ 0 or negative). Every signal comes out SELL, which is the conservative rule doing its job. Prophet is the worst model here: its smooth trend and seasonality curve overreacts on noisy daily prices. With real data, rerun `python -m mandi.report` to regenerate this table.

## How to run

```powershell
# 1. Setup (Python 3.12, from the project folder)
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env      # then paste your data.gov.in key into .env

# 2. Try everything on synthetic data (no API needed)
.venv\Scripts\python.exe -m mandi.pipeline demo
.venv\Scripts\streamlit.exe run app/dashboard.py

# 3. Real data
.venv\Scripts\python.exe -m mandi.pipeline backfill     # one-off history via the API
.venv\Scripts\python.exe -m mandi.pipeline import-csv data\import   # or: CSVs downloaded from the website
.venv\Scripts\python.exe -m mandi.pipeline transform    # clean + backtest + forecast
.venv\Scripts\python.exe -m mandi.pipeline run          # what the daily job runs

# 4. Tests and results table
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m mandi.report
```

**Getting the history (while the API is down):** on the [dataset page](https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity), log in, open **Data**, pick State = Maharashtra and a District, then **Preview & Download → Download**. Fill in the purpose form (it has a CAPTCHA), then download the file from **Download History**. Each file is the district's full history (all crops) with headers like `Arrival_Date,Commodity,…`. Put the files in `data\import\` (git-ignored) and run `import-csv data\import`. Re-importing is safe: rows are upserted on their natural key.

**Automation:** register the daily task once (commands at the top of [scripts/run_daily.ps1](scripts/run_daily.ps1)). It runs at 10:00 IST, or as soon as the PC is on, and pushes `data/published/` (signals, backtest, forecasts, summary) to GitHub. The database itself stays local: it holds the full raw history (60+ MB), which is too big to commit daily. Tests run on GitHub Actions on every push. The `daily-pipeline` workflow (needs the `DATA_GOV_IN_API_KEY` repository secret) is kept as a manual button in case GitHub's runners can reach the API again.

**Dashboard:** runs locally against `data/mandi.db`. (Hosting it on Streamlit Community Cloud needs it to read `data/published/` instead; see PLAN.md.)

## Project structure

```
mandi/            pipeline package (config, api, ingest, db, clean, models, backtest, forecast, alerts, demo, report, pipeline CLI)
scripts/          run_daily.ps1 for Windows Task Scheduler
app/dashboard.py  Streamlit app
tests/            pytest suite (ingest, retries, key redaction, cleaning, leakage, signal rule)
data/published/   daily results as small CSVs + summary.md (committed by the daily job)
data/mandi.db     the working database (git-ignored; rebuild with import-csv or backfill)
PLAN.md           decisions and why · BUILD_LOG.md  problems hit and how they were solved
```

## Limitations and honest caveats

- Mandi prices are close to a random walk over 1–2 weeks, so **naive is a hard baseline to beat**. The signal defaults to SELL unless a model has proven skill.
- Modal price varies with quality (variety/grade); a single daily median hides that.
- The source API was unreliable during development (HTTP 502 from India), and GitHub's US runners couldn't connect to it at all, so the daily job runs on a PC in India.
- Not financial advice.

## Data and licence

Prices: Directorate of Marketing & Inspection, Ministry of Agriculture & Farmers Welfare (Agmarknet), via [data.gov.in](https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity), under the Government Open Data License – India.
