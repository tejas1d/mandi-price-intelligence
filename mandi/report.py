"""Summaries of the results, for the README and for publishing to GitHub.

    python -m mandi.report                     # print the README table (real DB)
    python -m mandi.report data/demo.db        # ... for the synthetic demo
    python -m mandi.report --publish           # write data/published/ (daily job)

Why publish text instead of committing the database: data/mandi.db holds the
full raw history (~275k rows, 60+ MB). Committing a binary that size every day
would add gigabytes a year to the repository, and GitHub rejects files over
100 MB. The published CSVs are small, and git stores their daily changes as
tiny text diffs. The database itself can always be rebuilt (import-csv / backfill).
"""

import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pandas as pd

from . import config, db

PUBLISHED_DIR = config.DATA_DIR / "published"
PUBLISHED_TABLES = ("signals", "backtest", "forecasts", "run_info")


def summary_markdown(db_path: Path) -> str:
    with closing(sqlite3.connect(db_path)) as c:
        bt = pd.read_sql("SELECT * FROM backtest", c)
        sig = pd.read_sql("SELECT * FROM signals", c)
        rep = dict(c.execute("SELECT key, value FROM cleaning_report").fetchall())

    g = (bt.groupby(["crop", "horizon", "model"])
           .agg(series=("market", "nunique"),
                mape=("mape", "mean"),
                median_skill=("skill", "median"),
                beats_naive=("skill", lambda s: (s > 0).mean()))
           .reset_index())
    lines = ["| Crop | Horizon | Model | Series | Mean MAPE | Median skill vs naive | Series where it beats naive |",
             "|---|---|---|---|---|---|---|"]
    for r in g.sort_values(["crop", "horizon", "mape"]).itertuples():
        lines.append(f"| {r.crop} | {r.horizon}d | {r.model} | {r.series} | "
                     f"{r.mape:.2f} % | {r.median_skill:+.0%} | {r.beats_naive:.0%} |")
    counts = sig["signal"].value_counts().to_dict() if len(sig) else {}
    lines += ["",
              f"Backtest: {config.BACKTEST_FOLDS} rolling cutoffs, {config.BACKTEST_STEP_DAYS} days apart, per series.",
              f"Signals today: {counts}.",
              "Cleaning: " + ", ".join(f"{k}={v}" for k, v in rep.items()) + "."]
    return "\n".join(lines)


def publish(db_path: Path, out_dir: Path = PUBLISHED_DIR) -> list[Path]:
    """Write the small result tables as CSV + a Markdown summary."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    with closing(sqlite3.connect(db_path)) as c:
        for table in PUBLISHED_TABLES:
            df = db.read_table(c, table)
            if df.empty:
                continue
            path = out_dir / f"{table}.csv"
            df.to_csv(path, index=False, float_format="%.4f", lineterminator="\n")
            written.append(path)
    if written:
        path = out_dir / "summary.md"
        path.write_text(summary_markdown(db_path) + "\n", encoding="utf-8")
        written.append(path)
    return written


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    db_path = Path(args[0]) if args else config.DB_PATH
    if "--publish" in sys.argv:
        for p in publish(db_path):
            print(f"published {p.relative_to(config.ROOT)}")
    else:
        print(summary_markdown(db_path))
