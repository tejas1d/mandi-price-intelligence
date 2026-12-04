# 🌾 Mandi Price Intelligence

**Should a farmer near Wardha sell cotton, soybean or tur today, or hold for two weeks?**
This project collects daily government mandi prices, cleans them, forecasts 7 and 14 days ahead, checks honestly whether the forecasts beat a naive baseline, and turns them into a conservative **SELL / HOLD** signal. The results go to a Streamlit dashboard and a Telegram alert, and the whole pipeline runs every day on GitHub Actions.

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
    K[GitHub Actions cron<br/>10:00 IST daily] -.runs.-> B
```

| Stage | What it does | Key idea |
|---|---|---|
| **Extract** ([mandi/api.py](mandi/api.py), [mandi/ingest.py](mandi/ingest.py)) | Pages through the API for 5 Vidarbha districts; retries 429/5xx with exponential backoff; saves untouched responses to `data/raw/`. | Raw data is never edited, so cleaning can always be re-run. |
| **Load** ([mandi/db.py](mandi/db.py)) | `INSERT … ON CONFLICT DO UPDATE` on `(date, district, market, commodity, variety, grade)`. | Idempotency: re-running a day never duplicates rows. The daily job re-fetches 7 days to fill gaps left by outages. |
| **Transform** ([mandi/clean.py](mandi/clean.py)) | Merges name variants (`Arhar (Tur/Red Gram)(Whole)` vs `Arhar(Tur/Red Gram)(Whole)`), fixes prices typed per kg, repairs swapped min/max, drops implausible values and trailing-median outliers, then takes one median price per day and market plus a regional series. | The outlier filter only looks **backwards**, so no future information leaks into training data. |
| **Forecast** ([mandi/models.py](mandi/models.py), [mandi/backtest.py](mandi/backtest.py)) | Naive, 7-day moving average, LightGBM (lag, volatility and seasonality features; log-return target; quantile bands) and Prophet. | Rolling-origin backtest: 12 cutoffs, train only on the past, score MAE, MAPE, 80 % band coverage and **skill vs naive**. |
| **Decide** ([mandi/forecast.py](mandi/forecast.py)) | HOLD only if the best model beats naive by ≥ 5 % **and** expects a ≥ 3 % rise in 14 days; otherwise SELL. | A forecast without proven skill is not a reason to take a risk. |
| **Serve** ([app/dashboard.py](app/dashboard.py), [mandi/alerts.py](mandi/alerts.py)) | Price history with forecast bands, a backtest table, signals for all markets, a data-quality report; a Telegram message for Wardha. | |
| **Automate** ([.github/workflows](.github/workflows)) | Daily cron (fetch → transform → alert → commit DB) plus pytest on every push. | The job fails loudly when the API is down. |

## Results

> **Status:** the pipeline is complete and tested, but data.gov.in returned HTTP 502 for every keyed request on 2026-12-04 (see [BUILD_LOG.md](BUILD_LOG.md)). Real-data results will go here after the first successful `backfill`.

**Pipeline check on synthetic data** (`python -m mandi.pipeline demo`): random-walk prices with seasonality and deliberately injected mess. *These are not real market results.* They only prove the stages work together:

<!-- DEMO_RESULTS -->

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
.venv\Scripts\python.exe -m mandi.pipeline backfill     # one-off history
.venv\Scripts\python.exe -m mandi.pipeline transform    # clean + backtest + forecast
.venv\Scripts\python.exe -m mandi.pipeline run          # what the daily job runs

# 4. Tests
.venv\Scripts\python.exe -m pytest -q
```

**Automation:** push to GitHub, then add repository secrets `DATA_GOV_IN_API_KEY` (and optionally `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) under *Settings → Secrets and variables → Actions*. The `daily-pipeline` workflow runs at 10:00 IST and can also be started by hand.

**Dashboard hosting:** Streamlit Community Cloud → New app → this repo → `app/dashboard.py`. It reads the committed `data/mandi.db`.

## Project structure

```
mandi/            pipeline package (config, api, ingest, db, clean, models, backtest, forecast, alerts, demo, pipeline CLI)
app/dashboard.py  Streamlit app
tests/            pytest suite (ingest, retries, key redaction, cleaning, leakage, signal rule)
data/mandi.db     the database (committed by the daily job); data/raw/ is git-ignored
PLAN.md           decisions and why · BUILD_LOG.md  problems hit and how they were solved
```

## Limitations and honest caveats

- Mandi prices are close to a random walk over 1–2 weeks, so **naive is a hard baseline to beat**. The signal defaults to SELL unless a model has proven skill.
- Modal price varies with quality (variety/grade); a single daily median hides that.
- The source API was unreliable during development, and some Indian government servers block foreign IPs. If GitHub's runners can't reach it, run `python -m mandi.pipeline run` daily from Windows Task Scheduler instead.
- Not financial advice.

## Data and licence

Prices: Directorate of Marketing & Inspection, Ministry of Agriculture & Farmers Welfare (Agmarknet), via [data.gov.in](https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity), under the Government Open Data License – India.
