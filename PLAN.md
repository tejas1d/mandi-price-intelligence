# Mandi Price Intelligence — Plan

Daily cotton / soybean / tur prices for mandis around Wardha (Vidarbha): collect → store → clean → forecast 1–2 weeks ahead → dashboard → Telegram "sell or hold" alert → run daily.

## Status (2026-12-05)

All stages are built, 15 tests pass, and the full pipeline runs end-to-end on **synthetic** data (`python -m mandi.pipeline demo`, ~7 min). It's on GitHub, and the daily job is a Windows scheduled task.
**Real data is not loaded yet.** Our key is valid, but the public API server (`api.data.gov.in`) returns 502 after authorisation, while the website serves the same data fine (see BUILD_LOG 2026-12-05). Workaround: download CSVs from the website and run `import-csv`, then `transform`.

## Decisions (and why)

| Date | Decision | Why |
|---|---|---|
| 2026-12-04 | Source: data.gov.in **"Variety-wise Daily Market Prices Data of Commodity"** (`35985678-0d79-46b4-9ed6-6f13308a1d24`) | Official API with an `Arrival_Date` filter, so one source serves both backfill and daily updates. |
| 2026-12-04 | Not the "Current Daily Price" resource (`9ef84268-…`), not scraping Agmarknet 2.0 | The first has no history; the second has no documented API, and scrapers break. |
| 2026-12-04 | Python 3.12, project at `C:\dev\mandi-price-intelligence` | 3.12 has wheels for Prophet/LightGBM; a long path broke pip (MAX_PATH). |
| 2026-12-05 | Scope: Wardha + Nagpur, Amarawati, Akola, Chandrapur districts (was Amravati/Yavatmal) | Filter values must match the source exactly: it spells `Amarawati` and has no Yavatmal. |
| 2026-12-04 | ~~Scope: Wardha + Nagpur, Amravati, Yavatmal, Chandrapur districts~~ | The farmer's home mandis plus the big neighbouring Vidarbha markets that set prices. Easy to change in `mandi/config.py`. |
| 2026-12-04 | **SQLite** (not DuckDB / PostgreSQL) | Built into Python, zero setup, one file the GitHub Action can commit. Data is small (thousands of rows/year). Move to PostgreSQL only if many users write at once. |
| 2026-12-04 | Raw table + UPSERT on natural key `(date, district, market, commodity, variety, grade)` | Idempotent pipeline: re-running or overlapping fetches never duplicate rows. Raw is never edited; all derived tables are rebuilt from it. |
| 2026-12-04 | Daily job re-fetches the **last 7 days** | Catches late uploads and days missed while the API was down. |
| 2026-12-04 | Cleaning rules: canonical crop/market names, per-kg → per-quintal repair, plausible ranges, min/max repair, duplicates, **trailing** 15-report median outlier filter (> 40 % jump) | Each rule targets a known Agmarknet problem. The trailing window keeps future prices out of the past (no leakage). |
| 2026-12-04 | One price per (date, crop, market) = median across varieties; plus a regional "Vidarbha (median)" series | Varieties differ in quality; the median is robust. The regional series is steadier and covers markets with gaps. |
| 2026-12-04 | Calendar-daily series, forward-fill gaps ≤ 7 days | Bridges Sundays/holidays without inventing data across long gaps. |
| 2026-12-04 | Models: naive, 7-day moving average, LightGBM (direct, one model per horizon, log-return target, quantile bands), Prophet (home district + region only) | Baselines first. LightGBM uses lag/volatility/seasonality features. Prophet is slow, so it only runs where it matters. |
| 2026-12-04 | Evaluation: rolling-origin backtest, 24 cutoffs (12 proved too noisy) × 14 days apart, horizons 7 and 14; MAE, MAPE, 80 % band coverage, **skill vs naive** | The honest way to validate time series: the model never sees data after its cutoff. |
| 2026-12-04 | Signal rule: **HOLD only if** best model skill ≥ 5 % AND 14-day expected rise ≥ 3 %; otherwise SELL | Holding costs money (storage, interest, weight loss, risk). Without a proven edge, waiting is gambling. |
| 2026-12-04 | ~~GitHub Actions cron~~ → **Windows Task Scheduler on a PC in India** (`scripts/run_daily.ps1`), which commits and pushes `data/mandi.db`; GitHub Actions runs tests only, plus a manual pipeline button | GitHub's runners got `ConnectTimeout` to api.data.gov.in (likely geo-block). The DB is still versioned on GitHub. |
| 2026-12-04 | Circuit breaker: stop a fetch run after the first 3 requests fail | During an outage each request costs ~5 min of retries; 35 requests would exceed any job limit. |
| 2026-12-04 | Secrets via `.env` locally, GitHub secrets in CI; keys redacted from all error output | `requests` puts the full URL (with key) in exceptions. |

## Open questions / risks

- **API reliability**: 502s all of 2026-12-04. Retry logic and the 7-day overlap handle short outages; long ones need a manual `backfill`.
- ~~Date filter format~~ resolved: the source uses `dd/mm/yyyy`.
- ~~Field names~~ resolved: `Arrival Date`, `Commodity`, `Commodity Code`, `District`, `Grade`, `Market`, `Max Price`, `Min Price`, `Modal Price`, `State`, `Variety` (covered by a test).
- **Geo-blocking (confirmed for GitHub runners)**: the schedule depends on the home PC being on; `-StartWhenAvailable` catches up after downtime. Alternative: a GitHub self-hosted runner on the same PC.
- **History depth**: unknown until backfill. If it's shorter than ~1 year, consider a CEDA (Ashoka) backfill (non-commercial, credit required).

## Done

- [x] Researched data sources and API limits
- [x] Project folder, venv, git, `.gitignore`, `.env.example`
- [x] API client: paging, retry + backoff, key redaction
- [x] SQLite store with idempotent upserts; backfill + daily ingest
- [x] Cleaning layer with a data-quality report
- [x] Naive / moving-average / LightGBM / Prophet models, rolling backtest, SELL/HOLD rule
- [x] Streamlit dashboard (real + synthetic demo sources)
- [x] Telegram alerts (prints the message when not configured)
- [x] pytest suite, GitHub Actions for tests + daily pipeline
- [x] README with results table (`python -m mandi.report`)
- [x] Task Scheduler fallback script (`scripts/run_daily.ps1`)

## Next

1. When the API responds: `python -m mandi.pipeline backfill`, then `transform`. Check field names, history depth and the date format, and record the real backtest results in the README.
2. ~~GitHub repo + secret~~ done: https://github.com/tejas1d/mandi-price-intelligence (tests green). `MandiDaily` scheduled task registered 2026-12-05 (10:00 daily, runs when logged in, catches up after downtime). Check `data/logs/` after the first run.
3. Telegram bot via @BotFather; add the token and chat id.
4. Deploy the dashboard on Streamlit Community Cloud (reads `data/mandi.db` from the repo).
5. Ideas once real data exists: pool LightGBM across markets; add arrivals volume and MSP as features; per-crop thresholds.
