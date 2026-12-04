"""Fetch ONE day of mandi prices for Wardha district and save the raw response.

This is the "E" (Extract) of ETL, in its simplest form:
  1. Ask the data.gov.in API for every Wardha-district record on one date.
  2. Save the response to data/raw/ exactly as it came back (we never edit raw data;
     cleaning happens later, in a separate step, so we can always redo it).
  3. Print a quick summary so we can look at the data together.

We deliberately do NOT filter by commodity yet: first we want to SEE which crops
and mandis Wardha actually reports, and how their names are spelled.

Usage (from the project folder):
    .venv\\Scripts\\python.exe src\\fetch_one_day.py 03/12/2026
"""

import json
import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

# "Variety-wise Daily Market Prices Data of Commodity" on data.gov.in.
# Chosen because it supports a date filter (history), unlike the older
# "Current Daily Price" resource, which only holds today's snapshot.
RESOURCE_ID = "35985678-0d79-46b4-9ed6-6f13308a1d24"
BASE_URL = f"https://api.data.gov.in/resource/{RESOURCE_ID}"

PAGE_SIZE = 1000  # records per request; we page through with `offset`
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

# The API is sometimes slow or down (gateway 502s after ~60 s), so we retry.
TIMEOUT = (10, 90)  # (seconds to connect, seconds to wait for the answer)
MAX_ATTEMPTS = 3
RETRY_STATUSES = {429, 500, 502, 503, 504}  # "try again later" kinds of errors


def get_api_key() -> str:
    load_dotenv()  # reads .env into environment variables
    key = os.getenv("DATA_GOV_IN_API_KEY", "").strip()
    if not key:
        sys.exit("No API key found. Copy .env.example to .env and paste your key into it.")
    return key


def get_with_retry(params: dict, api_key: str) -> requests.Response:
    """GET with retries and exponential backoff (wait 5 s, then 10 s, ...).

    Error messages from `requests` contain the full URL, which includes the
    api-key. We replace the key with <KEY> before printing, so it never ends up
    in a terminal, a log file, or (later) public GitHub Actions logs.
    """
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = requests.get(BASE_URL, params=params, timeout=TIMEOUT)
            if resp.status_code not in RETRY_STATUSES:
                return resp
            problem = f"HTTP {resp.status_code}"
        except (requests.Timeout, requests.ConnectionError) as e:
            problem = f"{type(e).__name__}: {str(e).replace(api_key, '<KEY>')[:150]}"
        if attempt < MAX_ATTEMPTS:
            wait = 5 * 2 ** (attempt - 1)
            print(f"  attempt {attempt} failed ({problem}); retrying in {wait}s")
            time.sleep(wait)
    sys.exit(f"API still failing after {MAX_ATTEMPTS} attempts ({problem}). "
             "The server is probably down; try again later.")


def fetch_day(api_key: str, arrival_date: str) -> list[dict]:
    """Return every Wardha record for one date, following pagination."""
    records: list[dict] = []
    offset = 0
    while True:
        params = {
            "api-key": api_key,
            "format": "json",
            "limit": PAGE_SIZE,
            "offset": offset,
            "filters[State]": "Maharashtra",
            "filters[District]": "Wardha",
            "filters[Arrival_Date]": arrival_date,
        }
        resp = get_with_retry(params, api_key)
        print(f"GET offset={offset} -> HTTP {resp.status_code}")
        if resp.status_code != 200:
            # Don't use raise_for_status(): its message would include the key.
            sys.exit(f"API error HTTP {resp.status_code}: {resp.text[:300].replace(api_key, '<KEY>')}")
        body = resp.json()

        if offset == 0:
            # The API describes its own columns in `field`; print them once.
            print("Total records the API says exist:", body.get("total"))
            print("Fields:", [f.get("id") for f in body.get("field", [])])

        page = body.get("records", [])
        records.extend(page)
        if len(page) < PAGE_SIZE:  # a short page means this was the last one
            break
        offset += PAGE_SIZE
        time.sleep(1)  # be polite: no published rate limit, so don't hammer the server
    return records


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Give one date in dd/mm/yyyy form, e.g. 03/12/2026")
    arrival_date = sys.argv[1]

    records = fetch_day(get_api_key(), arrival_date)

    # Save raw, untouched. File name uses yyyy-mm-dd so files sort by date.
    d, m, y = arrival_date.split("/")
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out = RAW_DIR / f"wardha_{y}-{m}-{d}.json"
    out.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved {len(records)} records to {out}")

    if not records:
        print("No rows. Possible reasons: a holiday/Sunday, or the date format is wrong.")
        return

    # Quick look with pandas.
    df = pd.DataFrame(records)
    pd.set_option("display.width", 200, "display.max_columns", 20)
    print("\nFirst rows:\n", df.head(10))
    for col in ("Market", "Commodity"):
        if col in df.columns:
            print(f"\nRows per {col}:\n", df[col].value_counts())


if __name__ == "__main__":
    main()
