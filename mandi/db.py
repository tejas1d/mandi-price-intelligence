"""SQLite storage.

raw_prices is the append-only landing table (one row per variety/grade/day/market).
Writes are UPSERTs keyed on the natural key, so re-running a fetch never
creates duplicates (the pipeline is *idempotent*). Every other table is
derived and fully rebuilt from raw_prices on each run.
"""

import sqlite3
from pathlib import Path

import pandas as pd

SCHEMA = """
CREATE TABLE IF NOT EXISTS raw_prices (
    arrival_date TEXT NOT NULL,      -- ISO yyyy-mm-dd
    state        TEXT NOT NULL,
    district     TEXT NOT NULL,
    market       TEXT NOT NULL,
    commodity    TEXT NOT NULL,
    variety      TEXT NOT NULL DEFAULT '',
    grade        TEXT NOT NULL DEFAULT '',
    min_price    REAL,
    max_price    REAL,
    modal_price  REAL,
    fetched_at   TEXT NOT NULL,
    PRIMARY KEY (arrival_date, district, market, commodity, variety, grade)
);
CREATE TABLE IF NOT EXISTS fetch_log (
    run_at  TEXT NOT NULL,
    mode    TEXT NOT NULL,
    params  TEXT NOT NULL,
    rows    INTEGER NOT NULL,
    status  TEXT NOT NULL
);
"""

RAW_COLS = ["arrival_date", "state", "district", "market", "commodity", "variety",
            "grade", "min_price", "max_price", "modal_price", "fetched_at"]


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    return conn


def upsert_raw(conn: sqlite3.Connection, rows: list[dict]) -> int:
    if not rows:
        return 0
    placeholders = ", ".join("?" for _ in RAW_COLS)
    updates = ", ".join(f"{c}=excluded.{c}" for c in
                        ["min_price", "max_price", "modal_price", "fetched_at"])
    sql = (f"INSERT INTO raw_prices ({', '.join(RAW_COLS)}) VALUES ({placeholders}) "
           f"ON CONFLICT (arrival_date, district, market, commodity, variety, grade) "
           f"DO UPDATE SET {updates}")
    conn.executemany(sql, [tuple(r[c] for c in RAW_COLS) for r in rows])
    conn.commit()
    return len(rows)


def log_fetch(conn, run_at: str, mode: str, params: str, rows: int, status: str) -> None:
    conn.execute("INSERT INTO fetch_log VALUES (?, ?, ?, ?, ?)",
                 (run_at, mode, params, rows, status))
    conn.commit()


def read_table(conn, name: str) -> pd.DataFrame:
    exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                          (name,)).fetchone()
    return pd.read_sql(f"SELECT * FROM {name}", conn) if exists else pd.DataFrame()


def replace_table(conn, name: str, df: pd.DataFrame) -> None:
    df.to_sql(name, conn, if_exists="replace", index=False)
    conn.commit()
