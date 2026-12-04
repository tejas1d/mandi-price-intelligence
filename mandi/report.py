"""Print a Markdown summary of backtest results (for the README).

    python -m mandi.report                 # real database
    python -m mandi.report data/demo.db    # synthetic demo
"""

import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pandas as pd

from . import config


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


if __name__ == "__main__":
    print(summary_markdown(Path(sys.argv[1]) if len(sys.argv) > 1 else config.DB_PATH))
