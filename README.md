# 🌾 Mandi Price Intelligence

[![tests](https://github.com/tejas1d/mandi-price-intelligence/actions/workflows/tests.yml/badge.svg)](https://github.com/tejas1d/mandi-price-intelligence/actions/workflows/tests.yml)

**▶ Live dashboard: [vidarbha-mandi-prices.streamlit.app](https://vidarbha-mandi-prices.streamlit.app)** (updated by the daily job's push)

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
| **Serve** ([app/dashboard.py](app/dashboard.py), [mandi/alerts.py](mandi/alerts.py)) | A farmer-first dashboard: a plain SELL/WAIT answer with the reason, a sell-today-vs-wait calculator, price charts that run past today into a shaded 14-day forecast zone (hover any future day for the expected price and likely range; compare up to 3 markets), a click-to-jump market comparison, and forecast accuracy in plain words; a short daily Telegram alert for Wardha (one line per crop, detail only where waiting is advised, link to the dashboard). | Every number is shown next to how much to trust it. |
| **Automate** ([scripts/run_daily.ps1](scripts/run_daily.ps1), [.github/workflows](.github/workflows)) | Task Scheduler runs fetch → transform → alert daily, then publishes small result CSVs to `data/published/` and pushes them. GitHub Actions runs pytest on every push; the pipeline workflow is a manual button. | GitHub's runners can't connect to data.gov.in (likely geo-blocked), so the schedule runs from India. A circuit breaker stops a run within minutes when the API is down. |

## Results (real data)

**Data:** full history for 6 districts (Wardha, Nagpur, Amravati, Akola, Chandrapur, Yavatmal), **2001 → 2026-12-04**: 1.09 M rows downloaded, 275,691 for our three crops. **121 series** (crop × market, plus a regional median) have enough recent history to model; each is backtested on its last 10 years with 24 rolling cutoffs (about one year of out-of-sample forecasts).

| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |
|---|---|---|---|---|---|---|
| cotton | 7d | prophet | 9 | 2.66 % | -11% | 11% |
| cotton | 7d | naive | 30 | 3.13 % | +0% | 0% |
| cotton | 7d | lightgbm | 30 | 3.43 % | -11% | 13% |
| cotton | 7d | moving_avg_7 | 30 | 4.02 % | -23% | 10% |
| cotton | 14d | naive | 30 | 4.85 % | +0% | 0% |
| cotton | 14d | lightgbm | 30 | 4.95 % | -3% | 43% |
| cotton | 14d | moving_avg_7 | 30 | 5.21 % | -5% | 30% |
| cotton | 14d | prophet | 9 | 5.26 % | -4% | 11% |
| soybean | 7d | prophet | 9 | 4.83 % | -5% | 11% |
| soybean | 7d | naive | 56 | 5.50 % | +0% | 0% |
| soybean | 7d | lightgbm | 56 | 6.00 % | -14% | 21% |
| soybean | 7d | moving_avg_7 | 56 | 6.29 % | -17% | 18% |
| soybean | 14d | prophet | 9 | 7.44 % | -6% | 33% |
| soybean | 14d | naive | 56 | 8.64 % | +0% | 0% |
| soybean | 14d | lightgbm | 56 | 8.94 % | -6% | 36% |
| soybean | 14d | moving_avg_7 | 56 | 9.16 % | -6% | 27% |
| tur | 7d | prophet | 6 | 2.65 % | -8% | 0% |
| tur | 7d | naive | 34 | 3.49 % | +0% | 0% |
| tur | 7d | moving_avg_7 | 34 | 3.60 % | -8% | 38% |
| tur | 7d | lightgbm | 34 | 3.81 % | -6% | 29% |
| tur | 14d | naive | 35 | 5.41 % | +0% | 0% |
| tur | 14d | moving_avg_7 | 35 | 5.41 % | -1% | 46% |
| tur | 14d | prophet | 6 | 5.49 % | -17% | 0% |
| tur | 14d | lightgbm | 35 | 5.56 % | -0% | 49% |

Model choice (14-day horizon): each series picks its model on the older half of the cutoffs and is scored on the newer half.

| Crop | Series | Picked a model over naive | Median skill where picked | Same models on held-out cutoffs | Still ≥ 5% held out |
|---|---|---|---|---|---|
| cotton | 30 | 26 | +16.3% | -5.8% | 3 |
| soybean | 56 | 37 | +7.2% | -8.3% | 9 |
| tur | 35 | 26 | +11.4% | +6.4% | 14 |

Backtest: 24 rolling cutoffs, 14 days apart, per series.
Signals today: {'SELL': 115, 'HOLD': 6}.
Cleaning: raw_rows=275475, dropped_other_commodity=0, dropped_missing_or_zero=0, fixed_per_kg_units=12, dropped_out_of_range=6, fixed_min_max_swapped=1, dropped_duplicates=2231, dropped_outliers=1957, clean_rows=291529.

**How to read it.** *Skill* = how much lower a model's error is than naive ("the price stays the same"), on the same series and cutoffs. The first table scores every model on all 24 cutoffs. The second shows how each series' model was **chosen on the older 12 cutoffs and judged on the newer 12**. Mean MAPE isn't comparable across rows with different series counts: Prophet only runs on Wardha markets and the regional series.

**What it shows:**
- **No model beats naive on the median, for any crop or horizon.** Over 1–2 weeks, mandi prices behave close to a random walk, so "today's price" is very hard to beat. This is the expected result, and the reason the signal rule is conservative.
- **Models do help on some markets.** LightGBM beats naive on 13–49 % of series (best: tur at 14 days, 49 %). 49 of the 121 series have a model at least 5 % better than naive.
- **The winner's curse is real and large.** The model chosen per series looked 16 % (cotton), 7 % (soybean) and 11 % (tur) better than naive on the cutoffs it was chosen on. On the newer cutoffs it never saw, the same models scored −6 %, −8 % and +6 %. Picking the best of 4 noisy scores mostly picks luck. Only tur's advantage partly survives (14 of 26 chosen models stay ≥ 5 % better).
- **Today: 6 HOLD, 115 SELL.** A HOLD needs the chosen model to beat naive by ≥ 5 % **on the held-out cutoffs** *and* to expect a ≥ 3 % rise in 14 days. For **Wardha** itself, all three crops are SELL. The cotton model (Prophet) looked 19 % better than naive when chosen but was 13 % worse held out. Soybean stays with naive. The tur model holds up (+12 %) but expects too small a rise.

**Honest caveats:**
- *Small held-out sample:* each series' honest score rests on 12 forecasts, so a single market's number is still noisy. The rule (≥ 5 % held-out skill *and* ≥ 3 % expected rise) is deliberately strict for that reason.
- The first real run exposed five bugs that synthetic data never could. These include LightGBM silently falling back to naive on 97 of 121 series, and Prophet sitting 20 % below the market. All are fixed and tested; the stories are in [BUILD_LOG.md](BUILD_LOG.md).

<details><summary>Pipeline check on synthetic data (before real data was available)</summary>

`python -m mandi.pipeline demo` generates random-walk prices with seasonality and deliberately injected mess. As expected, no model showed skill there and every signal was SELL. Its only job is to prove the stages work together without the API.
</details>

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

**Dashboard:** runs locally against `data/mandi.db`. Without the database (e.g. on Streamlit Community Cloud) it reads the published CSVs in `data/published/`, including the last 3 years of clean prices, so the daily push also refreshes the hosted app. Cloud installs only `app/requirements.txt` (no LightGBM/Prophet). Pick a crop and market, and the five tabs answer: what should I do today, how has the price moved, which market pays best, and how far can the forecasts be trusted. Charts zoom with the mouse wheel and show values on hover; clicking a market in *Compare markets* switches to it.

**Telegram bot:** create a bot with @BotFather and put `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` (yours) in `.env`. The daily job sends the alert to you and to everyone who sent the bot `/start`. To make the bot *reply*, run `python -m mandi.bot` (it answers `/start`, `/today`, `/stop`, and gives help for anything else). It uses long polling, so it needs no public server. To keep it running, register it to start at logon:

```powershell
$a = New-ScheduledTaskAction -Execute "$PWD\.venv\Scripts\pythonw.exe" -Argument "-m mandi.bot --log data\logs\bot.log" -WorkingDirectory $PWD
$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName "MandiBot" -Action $a -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME) -Settings $s
```

Subscribers are kept in `data/subscribers.json` (git-ignored: chat ids are personal data). While the PC is off, messages wait on Telegram's side and are answered when it is back on.

## Project structure

```
mandi/            pipeline package (config, api, ingest, db, clean, models, backtest, forecast, alerts, bot, demo, report, pipeline CLI)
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
- The source API's gateway stalls requests that carry the default `python-requests` User-Agent (HTTP 502 after 60 s), which looked like a week-long outage; the client now sends its own name. GitHub's US runners couldn't connect to it at all, so the daily job runs on a PC in India.
- Not financial advice.

## Data and licence

Prices: Directorate of Marketing & Inspection, Ministry of Agriculture & Farmers Welfare (Agmarknet), via [data.gov.in](https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity), under the Government Open Data License – India.

## Contributors

- [Tejas Dongare (@tejas1d)](https://github.com/tejas1d)
- [@yashpotdukhe-beep](https://github.com/yashpotdukhe-beep)
