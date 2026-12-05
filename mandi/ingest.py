"""Extract + Load: fetch records from the API, normalise their shape, upsert into SQLite.

Two load patterns:
  backfill  - one-off history: every (district, commodity) pair, all dates.
  import-csv - a CSV downloaded from the website (works when the API is down).
  daily     - incremental: the last N days, per (date, district). Re-fetching a
              few overlapping days catches late uploads and days missed when the
              API was down; the upsert makes the overlap harmless.
"""

import gzip
import json
import re
from datetime import date, datetime, timedelta, timezone

from . import config, db
from .api import ApiError, DataGovClient

DATE_FORMATS = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d")

# Source column names vary between datasets/versions (e.g. "Min_x0020_Price").
FIELD_ALIASES = {
    "arrival_date": "arrival_date", "arrivaldate": "arrival_date",
    "state": "state", "district": "district", "market": "market",
    "commodity": "commodity", "variety": "variety", "grade": "grade",
    "min_price": "min_price", "min_x0020_price": "min_price", "minprice": "min_price",
    "max_price": "max_price", "max_x0020_price": "max_price", "maxprice": "max_price",
    "modal_price": "modal_price", "modal_x0020_price": "modal_price",
    "modalprice": "modal_price",
}


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9_]", "", name.strip().lower().replace(" ", "_"))


def parse_date(value) -> str | None:
    s = str(value).strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s[:10], fmt).date().isoformat()
        except ValueError:
            continue
    return None


def parse_price(value) -> float | None:
    try:
        x = float(str(value).replace(",", "").strip())
        return x if x == x else None  # drop NaN
    except (TypeError, ValueError):
        return None


def normalize_record(rec: dict, fetched_at: str) -> dict | None:
    """Map one API record to our raw_prices shape. Returns None if unusable."""
    out = {}
    for k, v in rec.items():
        canon = FIELD_ALIASES.get(_key(k))
        if canon:
            out[canon] = v
    d = parse_date(out.get("arrival_date", ""))
    if not d or not out.get("market") or not out.get("commodity"):
        return None
    clean_text = lambda x: re.sub(r"\s+", " ", str(x or "")).strip()
    return {
        "arrival_date": d,
        "state": clean_text(out.get("state")),
        "district": clean_text(out.get("district")),
        "market": clean_text(out.get("market")),
        "commodity": clean_text(out.get("commodity")),
        "variety": clean_text(out.get("variety")),
        "grade": clean_text(out.get("grade")),
        "min_price": parse_price(out.get("min_price")),
        "max_price": parse_price(out.get("max_price")),
        "modal_price": parse_price(out.get("modal_price")),
        "fetched_at": fetched_at,
    }


def all_commodity_names() -> list[str]:
    return [name for names in config.CROPS.values() for name in names]


def _canon(s: str) -> str:
    return re.sub(r"\s+", "", s).lower()


TARGET_COMMODITIES = {_canon(n) for n in all_commodity_names()}


def _save_raw(records: list[dict], tag: str) -> None:
    """Keep the untouched API response (raw zone) so cleaning can be redone."""
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = config.RAW_DIR / f"{tag}.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False)


def _fetch_and_store(client, conn, filters: dict, mode: str, tag: str,
                     keep_only_targets: bool) -> int:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        records = list(client.iter_records(filters))
    except ApiError as e:
        print(f"  FAILED {filters}: {e}")
        db.log_fetch(conn, now, mode, json.dumps(filters), 0, f"error: {e}"[:300])
        return -1
    _save_raw(records, tag)
    rows = [r for r in (normalize_record(x, now) for x in records) if r]
    if keep_only_targets:
        rows = [r for r in rows if _canon(r["commodity"]) in TARGET_COMMODITIES]
    n = db.upsert_raw(conn, rows)
    db.log_fetch(conn, now, mode, json.dumps(filters), n, "ok")
    print(f"  {filters} -> {len(records)} records, {n} kept")
    return n


BREAKER_FAILURES = 3   # this many failures before any success => API is down, stop


def _run_jobs(client, conn, jobs, mode: str, keep_only_targets: bool) -> dict:
    """Fetch each (filters, tag) job, with a circuit breaker: if the first
    BREAKER_FAILURES requests all fail, the API is down, so stop instead of
    spending ~5 minutes of retries on every remaining request."""
    stats = {"ok": 0, "failed": 0, "skipped": 0, "rows": 0}
    for i, (filters, tag) in enumerate(jobs):
        if stats["ok"] == 0 and stats["failed"] >= BREAKER_FAILURES:
            stats["skipped"] = len(jobs) - i
            print(f"  circuit breaker: first {stats['failed']} requests failed, API looks "
                  f"down; skipping {stats['skipped']} more. The next run will retry them.")
            break
        n = _fetch_and_store(client, conn, filters, mode, tag, keep_only_targets)
        stats["failed" if n < 0 else "ok"] += 1
        stats["rows"] += max(n, 0)
    return stats


def backfill(client: DataGovClient, conn, districts=None) -> dict:
    jobs = [({"State": config.STATE, "District": district, "Commodity": commodity},
             f"backfill_{district}_{_canon(commodity)}")
            for district in districts or config.DISTRICTS
            for commodity in all_commodity_names()]
    return _run_jobs(client, conn, jobs, "backfill", False)


def daily(client: DataGovClient, conn, days: int = 7, end: date | None = None,
          districts=None) -> dict:
    end = end or date.today()
    jobs = []
    for i in range(days):
        d = end - timedelta(days=i)
        for district in districts or config.DISTRICTS:
            jobs.append(({"State": config.STATE, "District": district,
                          "Arrival_Date": d.strftime("%d/%m/%Y")},
                         f"daily_{d.isoformat()}_{district}"))
    return _run_jobs(client, conn, jobs, "daily", True)


def import_csv(conn, path) -> dict:
    """Load a CSV downloaded from the data.gov.in website (Data tab ->
    Preview & Download -> Download). Same records as the API, so it goes
    through the same normaliser and the same idempotent upsert. Useful when
    the public API is down, and for one-off history backfills."""
    import csv
    from pathlib import Path
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(Path(path), newline="", encoding="utf-8-sig") as f:
        records = list(csv.DictReader(f))
    # Most rows are other crops (onion, wheat, ...): drop them before the
    # per-row normalising work. The commodity column is the same in both header
    # styles the site produces ("Commodity" in previews and downloads alike).
    ours = [x for x in records
            if _canon(str(x.get("Commodity", x.get("commodity", "")))) in TARGET_COMMODITIES]
    rows = [r for r in (normalize_record(x, now) for x in ours) if r]
    n = db.upsert_raw(conn, rows)
    db.log_fetch(conn, now, "csv", json.dumps({"file": Path(path).name}), n, "ok")
    print(f"  {Path(path).name}: {len(records)} records, {n} kept (our crops)")
    return {"records": len(records), "kept": n}
