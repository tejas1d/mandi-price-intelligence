"""Command-line entry point.

    python -m mandi.pipeline backfill          # one-off: all history
    python -m mandi.pipeline daily --days 7    # incremental fetch
    python -m mandi.pipeline import-csv FILE   # CSV downloaded from data.gov.in website
    python -m mandi.pipeline transform         # clean + backtest + forecast + signals
    python -m mandi.pipeline alert             # send Telegram message
    python -m mandi.pipeline run               # daily + transform + alert (the cron job)
    python -m mandi.pipeline demo              # synthetic data -> data/demo.db
"""

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from . import alerts, clean, config, db, demo, forecast, ingest
from .api import DataGovClient, get_api_key


def cmd_fetch(conn, mode: str, days: int) -> dict:
    client = DataGovClient(get_api_key())
    stats = ingest.backfill(client, conn) if mode == "backfill" else \
        ingest.daily(client, conn, days=days)
    print(f"{mode}: {stats}")
    return stats


def cmd_transform(conn) -> None:
    t0 = time.time()
    raw = db.read_table(conn, "raw_prices")
    prices, report = clean.clean_raw(raw)
    print("cleaning report:", json.dumps(report))
    db.replace_table(conn, "cleaning_report", _report_df(report))
    if prices.empty:
        # First run with the API down: nothing to clean or forecast yet.
        # Leave any earlier derived tables untouched rather than crashing.
        print("transform: no clean prices yet; skipping forecasting.")
        return
    db.replace_table(conn, "prices_clean", prices.assign(date=prices["date"].dt.date.astype(str)))

    fc, bt, sig = forecast.run(prices)
    for name, df in (("forecasts", fc), ("backtest", bt), ("signals", sig)):
        for c in ("as_of", "target_date"):
            if c in df:
                df[c] = df[c].dt.date.astype(str)
        db.replace_table(conn, name, df)
    db.replace_table(conn, "run_info", _report_df({
        "transformed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "series_modelled": int(sig.shape[0]),
        "latest_data_date": str(prices["date"].max().date()) if len(prices) else ""}))
    print(f"transform: {len(prices)} clean rows, {len(sig)} signals "
          f"in {time.time() - t0:.0f}s")


def _report_df(d: dict):
    import pandas as pd
    return pd.DataFrame({"key": list(d), "value": [str(v) for v in d.values()]})


def cmd_alert(conn) -> None:
    alerts.send(alerts.build_message(db.read_table(conn, "signals")))


def cmd_demo(path: Path) -> None:
    path.unlink(missing_ok=True)
    conn = db.connect(path)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = [r for r in (ingest.normalize_record(x, now) for x in demo.make_records()) if r]
    db.upsert_raw(conn, rows)
    print(f"demo: {len(rows)} synthetic raw rows -> {path}")
    cmd_transform(conn)
    print("\nAlert preview (demo data, not sent):\n")
    print(alerts.build_message(db.read_table(conn, "signals")))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="mandi.pipeline")
    p.add_argument("command", choices=["backfill", "daily", "import-csv", "transform",
                                       "alert", "run", "demo"])
    p.add_argument("files", nargs="*", type=Path,
                   help="import-csv: CSV files or folders downloaded from data.gov.in")
    p.add_argument("--days", type=int, default=7, help="days to (re)fetch in daily mode")
    p.add_argument("--db", type=Path, default=None, help="SQLite file to use")
    p.add_argument("--no-alert", action="store_true")
    a = p.parse_args(argv)

    if a.command == "demo":
        cmd_demo(a.db or config.DEMO_DB_PATH)
        return 0

    conn = db.connect(a.db or config.DB_PATH)
    if a.command == "import-csv":
        files = [f for p in a.files
                 for f in (sorted(p.glob("*.csv")) if p.is_dir() else [p])]
        if not files:
            print("Give one or more CSV files (or a folder of them).")
            return 1
        kept = sum(ingest.import_csv(conn, f)["kept"] for f in files)
        print(f"import-csv: {kept} rows for our crops from {len(files)} file(s). "
              "Next: python -m mandi.pipeline transform")
        return 0
    if a.command in ("backfill", "daily"):
        stats = cmd_fetch(conn, a.command, a.days)
        return 0 if stats["ok"] else 1
    if a.command == "transform":
        cmd_transform(conn)
    elif a.command == "alert":
        cmd_alert(conn)
    elif a.command == "run":
        stats = cmd_fetch(conn, "daily", a.days)
        if not stats["ok"]:
            print("Every fetch failed (API down?). Keeping yesterday's data; "
                  "the next run re-fetches the missed days.")
        cmd_transform(conn)
        if not a.no_alert:
            cmd_alert(conn)
        # Fail the CI job if nothing could be fetched, so the outage is visible.
        return 0 if stats["ok"] else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
