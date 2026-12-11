# Build Log

Problems hit, what was tried, what worked. (Interview material: for each one, be able to explain the cause and how it was found.)

---

## 2026-12-04 — `python` "not found", although Python is installed

- **Symptom:** `python --version` printed "Python was not found; run without arguments to install from the Microsoft Store".
- **Cause:** Windows ships "App execution aliases" that redirect `python` to the Microsoft Store when no Python is on `PATH`. The real installs (3.12 and 3.14) are reachable through the `py` launcher.
- **Fix:** Use `py -3.12 -m venv .venv` to create the venv, then use the venv's own Python (`.venv\Scripts\python.exe`). Inside the venv, the version is fixed and `PATH` doesn't matter.

## 2026-12-04 — pip broken right after creating the venv (`No module named 'pip._internal.utils'`)

- **Symptom:** `py -3.12 -m venv .venv` failed in `ensurepip`, and every later `pip` command crashed with `ModuleNotFoundError: No module named 'pip._internal.utils'`.
- **Hypothesis:** The error is inside pip itself, so the code isn't the problem: pip's files didn't get copied. The project folder had a very long path, so maybe it hit Windows' 260-character path limit (MAX_PATH).
- **Evidence:**
  - `site-packages` path length = 204 characters.
  - A deep pip file path = 262 characters (> 260).
  - Registry `LongPathsEnabled` = 0, so the limit is active.
  - The folder `pip\_internal\utils` did not exist.
- **Fix:** Moved the project to a short path, `C:\dev\mandi-price-intelligence`, and recreated the venv. pip installed fine. (Alternative: enable `LongPathsEnabled` in the registry. Rejected because it changes the whole system and some tools ignore it anyway.)
- **Lesson:** When an installer reports a module missing *from the tool itself*, check the files on disk (paths, permissions, disk space) before blaming code.

## 2026-12-04 — First real API call: `ReadTimeout` after 60 s

- **Symptom:** `fetch_one_day.py 03/12/2026` crashed with `requests.exceptions.ReadTimeout ... Read timed out. (read timeout=60)`.
- **Reading the traceback:** The connection and the TLS handshake succeeded (it failed in `recv`, i.e. while *waiting for the answer*). So the network was fine, and the server accepted the request but didn't reply in time.
- **Method: shrink the problem.** Timed four requests, from tiny to full-size:

  | Request | Result |
  |---|---|
  | No key | HTTP 400 in 0.6 s (the gateway works) |
  | Key, no filters, `limit=1` | HTTP 502 after 61 s |
  | Key + State/District filters, `limit=10` | HTTP 502 after 61 s |
  | Key + filters + date, `limit=1000` | HTTP 502 after 61 s |
  | Key, the *other* mandi dataset | Connection dropped |

- **Conclusion:** Even the smallest request fails, so the cause is not our filters or page size. A 502 arriving after almost exactly 60 s is a gateway timeout: data.gov.in's front server gave up waiting for its backend. Remaining question: is the backend down for everyone, or is it our brand-new key? (TODO: confirm.)
- **Code changes (true whatever the cause):**
  - Retry timeouts and 429/5xx errors up to 3 times, with exponential backoff (5 s, 10 s).
  - Separate connect and read timeouts.
  - **Security fix:** `requests` error messages include the full URL, *including the api-key*. `raise_for_status()` would have printed the key into the terminal, and later into public GitHub Actions logs. Errors are now printed with the key replaced by `<KEY>`.
- **Design lesson:** Government data sources go down. The daily pipeline must not assume every run succeeds: it should retry, and later be able to backfill days it missed.
- **Follow-up (same day, hours later):** Same 4 probes → still HTTP 502 after ~62 s on every keyed request; keyless still 400 in < 1 s. The outage lasted hours, so it's unlikely to be our query. Still unconfirmed: whether a brand-new key needs activation time.
- **What we did about it:** Built and tested the whole pipeline against a **synthetic** dataset (`mandi/demo.py`) that has the same record shape and the same known mess (name variants, per-kg typos, extra zeros, swapped min/max, missing Sundays). This kept the work unblocked without ever pretending synthetic numbers are real: the dashboard shows a DEMO banner whenever it reads them.

## 2026-12-05 — Bad key or broken server? Two cheap experiments settled it

- **Symptom:** ~24 h of HTTP 502 (after ~61 s) for every request with our key. Two hypotheses: (H1) the API is down, (H2) our new key isn't active.
- **Experiment 1: bypass the key.** The website's own *Preview* (Data tab → Maharashtra / Wardha) returned **77,880 records** instantly. So the data and the site work. The network log showed why: the website calls a *different* server (`www.data.gov.in/backend/dataapi/...`), not the public `api.data.gov.in`.
- **Experiment 2: a deliberately fake key.** `api.data.gov.in` answered `403 {"error": "Key not authorised"}` in 0.5 s. So the gateway *does* check keys, and ours passes that check (it never gets a 403). Requests fail only *after* authorisation.
- **Conclusion:** our key is valid; the public API's backend is broken, while the website's backend works. H1, narrowed to one server.
- **Workaround:** `python -m mandi.pipeline import-csv FILE` loads a CSV downloaded from the website through the same normaliser and idempotent upsert as the API. The pipeline doesn't depend on one access path.
- **Bonus findings from looking at real data for the first time** (now in a test that uses the exact headers):
  - **District filter values must match the source exactly.** The source says `Amarawati`, not `Amravati`; our filter would have silently returned 0 rows. `Yavatmal` isn't in the source's list at all, so Akola replaced it. The list also has duplicate spellings (Ahmednagar/Ahilyanagar, Sholapur/Solapur, Jalana/Jalna, Vashim/Washim).
  - Columns are `Arrival Date`, `Min Price`, `Max Price`, `Modal Price`, … (spaces); the normaliser maps them correctly.
  - Dates are `dd/mm/yyyy`, which confirms the format we send in `filters[Arrival_Date]`.
  - Markets are named like `APMC Arvi`; the cleaner strips `APMC`. Tur's third spelling, `Red gram/Arhar/Tur(whole)`, was already in the config.
- **Lesson:** "Silent zero rows" is the dangerous failure. A wrong filter value doesn't raise an error; it just returns nothing. Always check filter values against the source's own list.

## 2026-12-05 — First real data: three bugs the synthetic data could never show

Downloaded the full history for 6 districts from the website (login + one CAPTCHA per file; the file is built server-side and listed under *Download History*): **1,091,788 rows, 2001 → 2026-12-04**, of which 275,691 are cotton/soybean/tur. Import takes 16 s.

Before modelling anything, I profiled the data instead of trusting the cleaner. Each check found a bug:

1. **Market names: an alias split one market into two.**
   - *Symptom:* a survey of canonical names showed both `Amravati` (9,570 rows, ends 2025-11-03) and `Amarawati` (890 rows, starts 2025-11-01).
   - *Cause:* aliases ran *before* the `APMC` prefix was stripped. Plain `Amarawati` matched the alias; `APMC Amarawati` didn't, and became `Amarawati`.
   - *Fix:* normalise the form first (APMC, spelled-out "Agricultural Produce Market Committee", `, Tal … , Dist …` address tails, bracket spacing, case), then alias.
   - *Merge rule, decided with evidence:* two names are the same market only if they **don't report on the same days**. Yeotmal→Yavatmal (18 shared days, a 2026 rename) and Amarawati→Amravati (2 shared days) merge. Sindi vs Sindi(Selu) share **1,533** days with different prices, so they are two markets. My original alias `Sindi(Selu)→Sindi`, written from intuition, had been averaging two markets into one series. The same check keeps Ashti/Ashti(Karanja) and Umarkhed/Umarked(Danki) apart.

2. **The "plausible range" deleted a decade.**
   - *Symptom:* the cleaning report said `dropped_out_of_range: 46,563` (17 % of rows).
   - *Cause:* ranges were set from 2026 prices (cotton ≥ ₹3,000, soybean ≥ ₹2,000). The real median was ₹1,879 for cotton in 2006 and ₹1,040 for soybean in 2001, so 2001–2011 was almost entirely "out of range".
   - *Fix:* split the jobs. Absolute bounds now catch only the impossible and hold across all years. Typos relative to *recent* prices are the trailing-median outlier filter's job. The per-kg repair got its own fixed trigger (< ₹300/q) instead of being derived from the range floor.
   - *Lesson:* a fixed threshold on a nominal price silently encodes one year's price level.

3. **"7-day return" meant "7 rows ago".**
   - *Cause:* cotton and soybean markets close for months off-season. On a gappy index, `shift(7)` is 7 *observations*, so a feature could span 3 months, and the 14-day LightGBM target could really be a 3-month one. The synthetic data was gap-free, so no test could see it.
   - *Fix:* LightGBM builds features and targets on a calendar-daily index (`asfreq("D")`). Windows that cross a gap become NaN and drop out.
   - *Proof:* a new test with a 90-day gap fails on the old code and passes on the new.

4. **My gap fix created a new silent failure: LightGBM became naive.**
   - *Symptom:* the first real backtest gave LightGBM a median skill of exactly **+0 %**. For Wardha tur it was the "best model", yet its forecast equalled the last price to the rupee.
   - *Cause:* on the calendar-daily index, a strict 90-day window is NaN whenever a market had any gap in the last 90 days. The old code fell back to naive if *any* feature was NaN today, and dropped every training row with *any* NaN. Measured: **97 of 121** series fell back, and 71 % of training days were thrown away. The backtest had mostly compared naive with naive.
   - *Fix:* `min_periods` on the rolling windows, keep rows with NaN features (LightGBM routes missing values natively), and no fallback on a NaN feature.
   - *Proof:* a test with a recently reopened market asserts the forecast is not the last price; it fails on the old code.
   - *Lesson:* a skill of *exactly* 0 isn't "no skill", it's a sign the model never ran. A fallback that hides a failure needs a counter or a test.

5. **Prophet was 20 % off, at every cutoff.**
   - *Symptom:* tur 7-day skill −663 %, MAPE 17 %.
   - *Cause:* printing six cutoffs showed Prophet predicting ~₹7,200–7,800 while the market was ₹8,100–9,700. Prophet forecasts the level of its fitted trend curve, which (with a stiff trend) lagged a months-long rally. For a 7-day forecast, ignoring today's price is fatal.
   - *Fix:* anchor it. Apply Prophet's predicted *change* (today → t+h) to today's actual price. On Wardha its skill went from about −400 % to between −1 % and −24 %: no longer broken, still not better than naive. The backtest still judges it, so anchoring can't inflate it unfairly.

6. **25 minutes per run → 6.** The 121 series are independent, so they now run in a process pool (one per core, LightGBM pinned to 1 thread so 15 processes don't each spawn 16 threads). A test asserts the parallel output is identical to the serial one. The remaining time is mostly Prophet on the Wardha series.

**First real results:** no model beats naive on the median for any crop or horizon. LightGBM wins on 13–49 % of individual series. 7 HOLD / 114 SELL today. The open methodological issue is selection bias: the best model is chosen on the same folds that measure its skill (see PLAN Next).

Also decided: model only the last **10 years** (`MODEL_HISTORY_YEARS`). Older prices are a different regime (MSP levels, export rules) and slow every fit; `prices_clean` still keeps all of history.

Correction: on 2026-12-04 I wrote that Yavatmal "isn't in the source's district list". It is (as of today), so it is back in `DISTRICTS`.

## 2026-12-06 — The winner's curse: "best model" skill that was mostly luck

- **Symptom:** 49 of 121 series had a model ≥ 5 % better than naive, yet no model beat naive on the median. Seven series said HOLD.
- **Hypothesis:** Each series picks the lowest-error model out of 4, and that same error is then quoted as its skill. With noisy errors, the minimum of 4 is biased downwards: the winner is partly the luckiest, so its skill is overstated.
- **Test:** Split the 24 backtest cutoffs in time. Choose the model on the older 12, then score that model on the newer 12, which the choice never saw.
- **Evidence:**

  | Crop | Chosen models' skill, where chosen | Same models, held out |
  |---|---|---|
  | cotton | +16.3 % | −5.8 % |
  | soybean | +7.2 % | −8.3 % |
  | tur | +11.4 % | +6.4 % |

  Wardha cotton (Prophet): +19 % when chosen, −13 % held out.
- **Fix:** `backtest.split_cutoffs` / `summarize_split` and `forecast.choose_model`. The signal and the dashboard's "track record" use only the held-out skill. A test builds a model that is great on old cutoffs and bad on new ones, and checks that it gets chosen but can't trigger HOLD. HOLD went from 7 to 6.
- **Lesson:** Selecting on a score and reporting the same score is the same mistake as tuning on the test set. Any "pick the best" step needs a held-out evaluation after it.

---

## 2026-12-11 — The week-long "API outage" was our User-Agent

- **Symptom:** From 4 to 11 December every request to `api.data.gov.in` got HTTP 502 after ~61 s: with our key, with a fake key, with no key. It looked like the API was down, so the daily job added nothing for a week.
- **Clue:** A third-party mirror that also reads data.gov.in had Wardha prices for 10 December. So the API was answering *someone*.
- **Hypothesis 1, IPv6 vs IPv4:** `curl -4` and `curl -6` with our key both returned **200 in 0.4 s**. So the network was not the problem, and neither was the key.
- **Hypothesis 2, it's the client:** Only Python failed. The same request from `requests` with its default User-Agent (`python-requests/x.y`) got 502 after 60.9 s; with any other client name it got **200 in 0.9 s** (16 Wardha records). The gateway rejects that one User-Agent by stalling it, not with a clear 403.
- **Fix:** `config.USER_AGENT`, sent on every call by `DataGovClient`. A test asserts the default `python-requests` agent is never used. The next run fetched the missed days on its own (the 7-day overlap did the backfill).
- **Lesson:** "Down for everyone" needs a control. Compare clients (curl vs Python) before blaming the server. A 502 that arrives after exactly the gateway timeout can be a deliberate block, not an outage. (On 5 December a fake key still got a fast 403 from Python; by 8 December even keyless calls stalled. So the block probably started in between, on top of the backend problems seen on 4–5 December.)

---

## 2026-12-06 — CI hung for 6 hours on every push (fork + OpenMP deadlock)

- **Symptom:** The README badge said "tests failing". Since the commit that added parallel modelling, every GitHub Actions run sat in `python -m pytest` until GitHub's 6-hour limit cancelled it. Locally on Windows, the same 24 tests passed in 12 s.
- **Hypothesis:** Only the OS differs. `ProcessPoolExecutor` starts workers with `fork` on Linux and `spawn` on Windows. Earlier tests had already run LightGBM in the main process, which starts an OpenMP thread pool. `fork` copies the process but not its threads, so a child can inherit a lock that a now-missing thread was holding, and it waits forever.
- **Evidence:** The step log showed the job stuck in the pytest step. The hangs began exactly with the commit that added `test_parallel_run_matches_serial`, the first test to create a process pool after LightGBM had run.
- **Fix:** `ProcessPoolExecutor(..., mp_context=multiprocessing.get_context("spawn"))` on every OS, plus `timeout-minutes: 15` on the CI job so a future hang fails in minutes, not hours.
- **Lesson:** "Works on my machine" across OSes often means a different default. With threads plus `fork`, choose `spawn` explicitly, and always give CI a timeout.

---

## 2026-12-04 — Design notes worth explaining in an interview

- **Idempotent loads:** `raw_prices` has a natural primary key and every write is an UPSERT. Re-running a day, or overlapping the daily window by 7 days, can never create duplicates. A test proves it.
- **Leakage, twice:**
  1. Backtests use rolling origins: each model is trained only on data up to its cutoff. A test spies on `fit()` to prove no training window extends past its cutoff.
  2. The outlier filter in cleaning compares each price with the *trailing* median of earlier reports. A centred window would quietly use future prices to clean past ones, making the backtest look better than reality.
- **Why the naive baseline matters:** short-horizon commodity prices are close to a random walk. Any model must show positive *skill* (lower MAE than "price stays the same") before its forecast is allowed to trigger a HOLD.
- **LightGBM "failed" silently in the backtest:** 11/12 tests passed. The failing test showed LightGBM never appeared in the results, because every fit raised `scikit-learn is required for lightgbm.sklearn`. The backtest catches per-model errors (so one bad model can't kill a run), which also *hid* the failure. Fix: switched to LightGBM's native `lgb.train` API (no scikit-learn needed). Lesson: a test that checks *which models produced results* caught what a try/except swallowed.
- **12 backtest cutoffs were too noisy:** on one series LightGBM's skill was −67 % at 7 days but +16 % at 14 days. That's inconsistent, so most of it is luck. Doubled the cutoffs to 24 (about a year). Lesson: a skill number needs enough test points before it can drive a decision.
- **`with sqlite3.connect() as c` doesn't close the connection:** it only wraps a transaction (commit/rollback). On Windows the open handle would block deleting/rebuilding `demo.db` while the dashboard is running. Fix: `contextlib.closing(sqlite3.connect(...))`.
- **Rounding made a message contradict itself:** "only 5% more accurate (needs 5%)": a skill of 4.97 % was printed as 5 %. Fixed by showing two decimals near the threshold.
- **Dashboard check with Streamlit's `AppTest`:** ran the app headlessly to catch exceptions, then looked at it in a browser. The browser showed what the test couldn't: forecast lines were invisible (dark blue on a dark theme) and the signal text was truncated.
- **Crash on the very first scheduled run (caught before it happened):** before triggering the GitHub job, I asked: what will it *actually* see? An empty database, because the API is down. Running `transform` on an empty DB crashed with `Can only use .dt accessor with datetimelike values`: an empty DataFrame's `date` column has no datetime type. Fix: if there are no clean prices, record the cleaning report and skip forecasting. Added a test for it. Lesson: test the *first-run* and *empty-input* paths, not just the happy path with lots of data.
- **A run that would never finish while the API is down:** with 4 retries per request (~62 s each plus backoff), every request costs ~5 minutes when the API is down. The daily job makes 35 requests (7 days × 5 districts), about 2.7 hours, far past the 60-minute job limit. Fix: a **circuit breaker**. If the first 3 requests all fail, stop and leave the rest for the next run (the 7-day overlap re-fetches them). Tested with a fake session that always returns 502.
- **Empty GitHub Actions log:** the first daily run showed no output for minutes. Python buffers stdout when it isn't writing to a terminal, so prints only appear at exit. Fix: `PYTHONUNBUFFERED=1` in the workflow.
- **GitHub's servers can't reach the API at all (first real CI run, 2026-12-04):** from home, the API gateway answers (with 502s). From GitHub's runners, it doesn't even accept the TCP connection: `ConnectionError` / `ConnectTimeout` before any HTTP status. A different failure mode from a different network points to a **geo/IP block**, which is common for Indian government servers. Decision: run the daily job from a PC in India (Windows Task Scheduler + `scripts/run_daily.ps1`, which also pushes `data/mandi.db` to GitHub); keep the GitHub workflow as a manual button and use GitHub only for tests. The circuit breaker paid off: the failed CI run stopped in under 4 minutes, and the public log showed `api-key=<KEY>`, so the redaction works.
- **Windows PowerShell 5.1 log problems in `run_daily.ps1`:** the first real test pushed the DB fine, but the log was unreadable. `*>>` writes UTF-16 (a space between every letter), and PS 5.1 wraps git's ordinary stderr progress lines as `NativeCommandError` records. Fix: run each command via `cmd /c "... 2>&1"`, pipe into `Out-File -Encoding utf8`, and set `[Console]::OutputEncoding` to UTF-8 so `₹` and emoji survive. Tested with a stand-in script printing `₹7,200 🌾`. The `.ps1` itself is kept pure ASCII, because PS 5.1 reads BOM-less scripts as ANSI.
- **Two pip installs at once:** a `pip install` left running in the background plus a second one started later both wrote into the same venv. Lesson: check for running installers (`tasklist | findstr python`) before starting another; concurrent installs into one environment can corrupt it.
