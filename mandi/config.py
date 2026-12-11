"""All tunable settings in one place, so code never hides magic numbers."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
DB_PATH = Path(os.getenv("MANDI_DB", DATA_DIR / "mandi.db"))
DEMO_DB_PATH = DATA_DIR / "demo.db"

# --- Source: data.gov.in "Variety-wise Daily Market Prices Data of Commodity" ---
RESOURCE_ID = "35985678-0d79-46b4-9ed6-6f13308a1d24"
API_URL = f"https://api.data.gov.in/resource/{RESOURCE_ID}"
API_KEY_ENV = "DATA_GOV_IN_API_KEY"
PAGE_SIZE = 1000
TIMEOUT = (10, 90)          # (connect, read) seconds
MAX_ATTEMPTS = 4
PAUSE_BETWEEN_CALLS = 1.0   # seconds; no published rate limit, so be polite
# The gateway answers requests whose User-Agent is the `requests` default
# ("python-requests/x.y") with HTTP 502 after ~60 s, and the same call with any
# other client name in under a second (measured 2026-12-11). That looked like a
# week-long outage. Send a plain client name of our own instead.
USER_AGENT = "open-data-client/1.0"

# --- Scope ---
STATE = "Maharashtra"
HOME_DISTRICT = "Wardha"
# Wardha and its neighbours: the big Vidarbha cotton / soybean / tur markets.
# Spelled EXACTLY as the source's district list (checked 2026-12-05): the API
# filter is an exact match, so "Amravati" would silently return 0 rows.
DISTRICTS = ["Wardha", "Nagpur", "Amarawati", "Akola", "Chandrapur", "Yavatmal"]

# Canonical crop -> every spelling seen in the source (matching ignores case/spaces).
CROPS = {
    "cotton": ["Cotton"],
    "soybean": ["Soyabean", "Soybean"],
    "tur": [
        "Arhar (Tur/Red Gram)(Whole)",
        "Arhar(Tur/Red Gram)(Whole)",
        "Red gram/Arhar/Tur(whole)",
        "Red Gram",
    ],
}

# Absolute sanity bounds in Rs/quintal: catch only the impossible. They must hold
# for every year in the data: the real downloads go back to 2001, when soybean
# traded around Rs 1,000 (a 2026-sized floor of Rs 2,000 silently dropped 17 % of
# all rows, i.e. most of 2001-2011). Typos *relative to recent prices* are the
# trailing-median outlier filter's job, not this one.
PLAUSIBLE_RANGE = {
    "cotton": (800, 20000),
    "soybean": (500, 12000),
    "tur": (800, 20000),
}
# A modal price below this is a per-kg entry (no crop here ever traded under
# Rs 300/quintal); it is repaired x100 if that lands inside the bounds above.
PER_KG_BELOW = 300

# Model only the most recent years. Older prices belong to a different regime
# (MSP levels, export rules, the 2021-22 cotton spike) and slow every fit;
# cleaning still keeps all of history in prices_clean.
MODEL_HISTORY_YEARS = 10

# Renamed markets -> one canonical name. Matched after APMC prefixes, address
# tails, bracket spacing and case are normalised (see clean.canonical_market),
# so one entry covers every spelling. Each merge was checked on the real data
# (2026-12-05): the two names must NOT report on the same days. Names that do
# overlap are different markets and stay separate: Sindi vs Sindi(Selu) (1,533
# shared days), Ashti vs Ashti(Karanja), Umarkhed vs Umarked(Danki).
MARKET_ALIASES = {
    "Amarawati": "Amravati",            # renamed Nov 2025; 2 shared days
    "Amravati(F&V)": "Amravati",
    "Yeotmal": "Yavatmal",              # renamed Apr-May 2026; 18 shared days
    "Sindi Branch Seloo": "Sindi(Selu)",  # Selu sub-yard of Sindi APMC
}

REGION_MARKET = "Vidarbha (median)"   # synthetic series: median across markets

# --- Forecasting ---
HORIZONS = [7, 14]                 # days ahead
SIGNAL_HORIZON = 14
MIN_HISTORY_DAYS = 180             # observations needed before we model a series
STALE_AFTER_DAYS = 30              # skip markets that stopped reporting
BACKTEST_FOLDS = 24               # ~1 year of 14-day steps; 12 proved too noisy
BACKTEST_STEP_DAYS = 14
FFILL_LIMIT_DAYS = 7               # bridge Sundays/holidays, not long gaps
USE_PROPHET = os.getenv("MANDI_USE_PROPHET", "1") == "1"
# Series are independent, so they are modelled in parallel processes.
# One core is left free for the rest of the machine.
N_JOBS = int(os.getenv("MANDI_JOBS", max(1, (os.cpu_count() or 2) - 1)))

# --- Sell/hold rule ---
# Holding grain 2 weeks costs money (storage, interest, weight loss, risk).
# Only say HOLD if the expected gain beats this AND the model has proven skill.
HOLD_THRESHOLD = 0.03              # +3 % expected price rise
MIN_SKILL = 0.05                   # model MAE must be >= 5 % better than naive
