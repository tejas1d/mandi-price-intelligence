# Mandi Price Intelligence — Plan

Daily cotton / soybean / tur prices for mandis around Wardha (Vidarbha): collect → store → clean → forecast 1–2 weeks ahead → dashboard → Telegram "sell or hold" alert → run daily.

## Status (2026-12-06)

**Running on real data.** Full history for 6 districts (2001 → 2026-12-04) was imported from website CSVs. 121 series are backtested and forecast in ~6 min (parallel), and results are in the README and `data/published/`. Headline: no model beats naive on the median, and 7 of 121 series get HOLD today (Wardha: SELL for all three crops). 22 tests pass.
**Update 2026-12-11:** the API "outage" was the gateway rejecting the `python-requests` User-Agent (BUILD_LOG). With a plain client name the API answers in under a second, and the daily job fetches new days on its own again; CSV downloads are only needed for a fresh full history.

## Decisions (and why)

| Date | Decision | Why |
|---|---|---|
| 2026-12-04 | Source: data.gov.in **"Variety-wise Daily Market Prices Data of Commodity"** (`35985678-0d79-46b4-9ed6-6f13308a1d24`) | Official API with an `Arrival_Date` filter, so one source serves both backfill and daily updates. |
| 2026-12-04 | Not the "Current Daily Price" resource (`9ef84268-…`), not scraping Agmarknet 2.0 | The first has no history; the second has no documented API, and scrapers break. |
| 2026-12-04 | Python 3.12, project at `C:\dev\mandi-price-intelligence` | 3.12 has wheels for Prophet/LightGBM; a long path broke pip (MAX_PATH). |
| 2026-12-05 | Scope: Wardha + Nagpur, Amarawati, Akola, Chandrapur, Yavatmal districts | Filter values must match the source exactly (it spells `Amarawati`). Yavatmal was briefly dropped on a wrong reading of the district list; it is there. |
| 2026-12-05 | **Real history from website CSV downloads** (6 files, 1.09 M rows, 2001 → today) | The public API is broken (502); the website serves the same dataset. Login + one CAPTCHA per district, so a person must click; `import-csv` does the rest in 16 s. |
| 2026-12-05 | Market aliases merge two names **only if they never report on the same days** | Evidence over intuition: my guessed alias `Sindi(Selu)→Sindi` merged two real markets (1,533 shared days). Renames (Yeotmal→Yavatmal, Amarawati→Amravati) barely overlap. |
| 2026-12-05 | Price bounds: wide absolute sanity limits + trailing-median filter; per-kg repair below ₹300 | 2026-level floors deleted most of 2001–2011 (17 % of rows). |
| 2026-12-05 | LightGBM features/targets on a calendar-daily index | Seasonal markets have month-long gaps; `shift(k)` on a gappy index means k rows, not k days. |
| 2026-12-05 | LightGBM keeps rows with missing features (native NaN handling, `min_periods` windows); no naive fallback on a NaN feature | The strict version silently turned LightGBM into naive on 97 of 121 real series. |
| 2026-12-05 | Prophet **anchored** to today's price (uses its predicted change, not its curve level) | Unanchored, it sat ~20 % below the market after a rally (skill −663 %). Still judged against naive in the backtest. |
| 2026-12-05 | Model series in parallel processes (`N_JOBS` = cores − 1; LightGBM 1 thread each) | Series are independent: 25 min → 6 min on 16 cores. A test checks parallel output equals serial. |
| 2026-12-05 | Model only the last 10 years (`MODEL_HISTORY_YEARS`) | Older prices are a different regime (MSP, export rules) and slow every fit. Cleaning keeps all history. |
| 2026-12-06 | Telegram bot replies via **long polling** from the home PC (`MandiBot` task at logon); subscribers in a git-ignored JSON file | No public server needed (a webhook would need one), and messages sent while the PC is off wait up to 24 h on Telegram. Chat ids are personal data, so they stay out of git. |
| 2026-12-06 | **Choose each series' model on the older 12 backtest cutoffs, judge it (and gate HOLD) on the newer 12** | Choosing and scoring on the same cutoffs flattered the winner: chosen cotton models went from +16 % to −6 % skill once held out. Newer half for scoring, since it is closest to today. |
| 2026-12-06 | Dashboard reads `data/published/` (incl. last 3 years of prices) when there is no database; hosted on Streamlit Community Cloud with a slim `app/requirements.txt` | The cloud app has no 60 MB DB and no need for LightGBM/Prophet. The daily job's push redeploys it with fresh results. |
| 2026-12-05 | **Stop committing `data/mandi.db`**; publish `data/published/*.csv` + `summary.md` daily | The DB is 60+ MB of raw history: committed daily it adds GBs/year and nears GitHub's 100 MB file limit. Small CSVs diff well in git. |
| 2026-12-04 | ~~Scope: Wardha + Nagpur, Amravati, Yavatmal, Chandrapur districts~~ | The farmer's home mandis plus the big neighbouring Vidarbha markets that set prices. Easy to change in `mandi/config.py`. |
| 2026-12-04 | **SQLite** (not DuckDB / PostgreSQL) | Built into Python, zero setup, one file. Data is modest (~275 k rows for 25 years × 6 districts × 3 crops). Move to PostgreSQL only if many users write at once. |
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
- ~~History depth~~ resolved: 2001 → today for all six districts.
- **Daily run time**: the full transform (121 series × 24-fold backtest) takes tens of minutes. Backtests change little day to day, so they could run weekly while forecasts refresh daily.
- **The daily API fetch still depends on api.data.gov.in recovering.** Until then, new days arrive only via manual CSV downloads.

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
- [x] Real data: 6 district CSVs imported; cleaning fixed for real-world names, old price levels and seasonal gaps; first real backtest

## Next

1. ~~First real data~~ done 2026-12-05 via CSV import. Keep checking whether `api.data.gov.in` recovers (the daily job logs it).
2. ~~GitHub repo + secret~~ done: https://github.com/tejas1d/mandi-price-intelligence (tests green). `MandiDaily` scheduled task registered 2026-12-05 (10:00 daily, runs when logged in, catches up after downtime). Check `data/logs/` after the first run.
3. ~~Telegram bot~~ done 2026-12-06: daily alert to the owner + `/start` subscribers; `mandi.bot` replies to `/start`, `/today`, `/stop` (Task Scheduler `MandiBot`, at logon).
4. Deploy the dashboard on Streamlit Community Cloud: make it read `data/published/` (plus a published recent-prices CSV) when `data/mandi.db` is absent.
5. ~~Fix the winner's curse~~ done 2026-12-06: models are chosen on the older 12 cutoffs and judged on the newer 12.
6. Backtest weekly, forecast daily: backtest results barely change day to day.
7. Ideas: pool LightGBM across markets; add arrivals volume and MSP as features; per-crop thresholds.
