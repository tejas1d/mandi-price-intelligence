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
PUBLISHED_TABLES = ("signals", "backtest", "forecasts", "run_info", "cleaning_report")
# The hosted dashboard (Streamlit Cloud) has no database, so it also needs recent
# clean prices for its charts: 3 years is ~49k rows (~2 MB) and changes by only a
# few rows a day, so git stores the daily update as a small diff.
PUBLISHED_PRICE_YEARS = 3
PRICE_COLUMNS = ["date", "crop", "district", "market", "modal_price"]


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
    lines += winners_curse_table(sig)
    counts = sig["signal"].value_counts().to_dict() if len(sig) else {}
    lines += ["",
              f"Backtest: {config.BACKTEST_FOLDS} rolling cutoffs, {config.BACKTEST_STEP_DAYS} days apart, per series.",
              f"Signals today: {counts}.",
              "Cleaning: " + ", ".join(f"{k}={v}" for k, v in rep.items()) + "."]
    return "\n".join(lines)


def winners_curse_table(sig: pd.DataFrame) -> list[str]:
    """How much the chosen model's skill shrinks once it is scored on backtest
    cutoffs it was not chosen on (signals.skill_select vs signals.skill)."""
    if sig.empty or "skill_select" not in sig:
        return []
    picked = sig[sig["best_model"] != "naive"]
    lines = ["", f"Model choice ({config.SIGNAL_HORIZON}-day horizon): each series picks its "
             "model on the older half of the cutoffs and is scored on the newer half.", "",
             "| Crop | Series | Picked a model over naive | Median skill where picked | "
             "Same models on held-out cutoffs | Still ≥ " f"{config.MIN_SKILL:.0%} held out |",
             "|---|---|---|---|---|---|"]
    for crop, g in sig.groupby("crop"):
        p = picked[picked["crop"] == crop]
        lines.append(
            f"| {crop} | {len(g)} | {len(p)} | "
            + (f"{p['skill_select'].median():+.1%} | {p['skill'].median():+.1%} | "
               f"{(p['skill'] >= config.MIN_SKILL).sum()} |" if len(p) else "– | – | 0 |"))
    return lines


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
        prices = db.read_table(c, "prices_clean")
        if not prices.empty:
            since = (pd.to_datetime(prices["date"]).max()
                     - pd.DateOffset(years=PUBLISHED_PRICE_YEARS)).date().isoformat()
            prices = prices[prices["date"] >= since][PRICE_COLUMNS].sort_values(
                ["crop", "market", "date"])
            path = out_dir / "prices.csv"
            prices.to_csv(path, index=False, float_format="%.1f", lineterminator="\n")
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
