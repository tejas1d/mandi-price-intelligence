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

# --- Scope ---
STATE = "Maharashtra"
HOME_DISTRICT = "Wardha"
# Wardha and its neighbours: the big Vidarbha cotton / soybean / tur markets.
# Spelled EXACTLY as the source's district list (checked 2026-12-05): the API
# filter is an exact match, so "Amravati" would silently return 0 rows.
# Yavatmal is not in the source's list at all, so Akola (a major Vidarbha
# cotton/soybean market) takes its place.
DISTRICTS = ["Wardha", "Nagpur", "Amarawati", "Akola", "Chandrapur"]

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

# Plausible modal price range in Rs/quintal; used to catch unit errors and typos.
PLAUSIBLE_RANGE = {
    "cotton": (3000, 15000),
    "soybean": (2000, 10000),
    "tur": (3000, 16000),
}

# Known duplicate/variant market names -> one canonical name.
MARKET_ALIASES = {
    "Amarawati": "Amravati",
    "Amravati(F&V)": "Amravati",
    "Sindi(Selu)": "Sindi",
    "Hinganghat APMC": "Hinganghat",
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

# --- Sell/hold rule ---
# Holding grain 2 weeks costs money (storage, interest, weight loss, risk).
# Only say HOLD if the expected gain beats this AND the model has proven skill.
HOLD_THRESHOLD = 0.03              # +3 % expected price rise
MIN_SKILL = 0.05                   # model MAE must be >= 5 % better than naive
