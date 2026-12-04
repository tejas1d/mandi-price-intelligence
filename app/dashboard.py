"""Streamlit dashboard.  Run:  streamlit run app/dashboard.py"""

import sqlite3
from contextlib import closing
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mandi import config  # noqa: E402

st.set_page_config(page_title="Mandi Price Intelligence", page_icon="🌾", layout="wide")


def has_data(path: Path) -> bool:
    if not path.exists():
        return False
    with closing(sqlite3.connect(path)) as c:
        return bool(c.execute("SELECT count(*) FROM sqlite_master "
                              "WHERE name='signals'").fetchone()[0])


@st.cache_data(ttl=600)
def load(path: str, _mtime: float) -> dict[str, pd.DataFrame]:
    with closing(sqlite3.connect(path)) as c:
        names = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        return {n: pd.read_sql(f"SELECT * FROM {n}", c) for n in names
                if n in ("prices_clean", "forecasts", "backtest", "signals",
                         "cleaning_report", "run_info")}


# ---------- choose data source ----------
sources = {}
if has_data(config.DB_PATH):
    sources["Real data (data.gov.in)"] = config.DB_PATH
if has_data(config.DEMO_DB_PATH):
    sources["Synthetic demo data"] = config.DEMO_DB_PATH
if not sources:
    st.error("No data yet. Run `python -m mandi.pipeline backfill` then "
             "`python -m mandi.pipeline transform` (or `... demo` to try it out).")
    st.stop()

st.sidebar.title("🌾 Mandi Price Intelligence")
src_name = st.sidebar.radio("Data source", list(sources))
path = sources[src_name]
d = load(str(path), path.stat().st_mtime)
is_demo = path == config.DEMO_DB_PATH
if is_demo:
    st.warning("⚠️ **DEMO MODE: synthetic prices, not real market data.** "
               "Use it to explore the app; never use it for decisions.")

prices = d["prices_clean"].assign(date=lambda x: pd.to_datetime(x["date"]))
signals = d.get("signals", pd.DataFrame())
fc = d.get("forecasts", pd.DataFrame())
bt = d.get("backtest", pd.DataFrame())

crop = st.sidebar.selectbox("Crop", sorted(prices["crop"].unique()),
                            format_func=str.title)
markets = sorted(prices.loc[prices["crop"] == crop, "market"].unique(),
                 key=lambda m: (m != config.REGION_MARKET, m))
market = st.sidebar.selectbox("Market", markets)
days_back = st.sidebar.slider("History shown (days)", 30, 1000, 120, step=30)

st.title(f"{crop.title()} · {market}")
st.caption("Modal price in ₹ per quintal (100 kg). Source: Agmarknet via data.gov.in.")

# ---------- signal ----------
sig = signals[(signals["crop"] == crop) & (signals["market"] == market)] \
    if not signals.empty else pd.DataFrame()
if sig.empty:
    st.info("No forecast for this market (not enough recent history). "
            f"A market needs {config.MIN_HISTORY_DAYS}+ reported days.")
else:
    s = sig.iloc[0]
    callout = st.warning if s["signal"] == "HOLD" else st.success
    callout(f"### {'🟡 HOLD' if s['signal'] == 'HOLD' else '🟢 SELL NOW'}\n{s['reason']}")
    c1, c2, c3 = st.columns(3)
    c1.metric(f"Last price ({s['as_of']})", f"₹{s['last_price']:,.0f}")
    c2.metric(f"{s['horizon']}-day forecast", f"₹{s['forecast_price']:,.0f}",
              f"{s['expected_change']:+.1%}")
    c3.metric("Best model", s["best_model"], f"skill {s['skill']:+.0%} vs naive")

# ---------- chart ----------
hist = prices[(prices["crop"] == crop) & (prices["market"] == market)]
hist = hist[hist["date"] >= hist["date"].max() - pd.Timedelta(days=days_back)]
layers = [alt.Chart(hist).mark_line(color="#4c78a8").encode(
    x=alt.X("date:T", title=None),
    y=alt.Y("modal_price:Q", title="₹ / quintal", scale=alt.Scale(zero=False)),
    tooltip=["date:T", alt.Tooltip("modal_price:Q", format=",.0f"), "n_rows:Q"])]
if not fc.empty:
    f = fc[(fc["crop"] == crop) & (fc["market"] == market)].copy()
    if not f.empty:
        f["target_date"] = pd.to_datetime(f["target_date"])
        models = st.multiselect("Forecast models", sorted(f["model"].unique()),
                                default=[m for m in [sig.iloc[0]["best_model"] if not sig.empty
                                                     else None, "naive"] if m])
        f = f[f["model"].isin(models)]
        anchor = hist.sort_values("date").tail(1)
        if not anchor.empty and not f.empty:
            starts = pd.DataFrame([{"model": m, "target_date": anchor["date"].iloc[0],
                                    "yhat": anchor["modal_price"].iloc[0],
                                    "lo": anchor["modal_price"].iloc[0],
                                    "hi": anchor["modal_price"].iloc[0]} for m in models])
            f = pd.concat([starts, f], ignore_index=True)
            palette = alt.Scale(domain=["naive", "moving_avg_7", "lightgbm", "prophet"],
                                range=["#9e9e9e", "#2ca02c", "#ff7f0e", "#d62728"])
            base = alt.Chart(f).encode(x="target_date:T",
                                       color=alt.Color("model:N", scale=palette))
            layers += [base.mark_area(opacity=0.15).encode(y="lo:Q", y2="hi:Q"),
                       base.mark_line(strokeDash=[5, 3], point=True).encode(
                           y="yhat:Q", tooltip=["model", "target_date:T",
                                                alt.Tooltip("yhat:Q", format=",.0f")])]
st.altair_chart(alt.layer(*layers).properties(height=380), width="stretch")
st.caption("Shaded band = 80 % prediction interval.")

# ---------- backtest ----------
st.subheader("How good are the forecasts? (rolling-origin backtest)")
b = bt[(bt["crop"] == crop) & (bt["market"] == market)] if not bt.empty else bt
if b.empty:
    st.write("No backtest for this series.")
else:
    show = b[["model", "horizon", "mae", "mape", "coverage", "skill", "n"]].copy()
    show.columns = ["Model", "Horizon (days)", "MAE (₹)", "MAPE %", "80% band coverage",
                    "Skill vs naive", "Forecasts tested"]
    st.dataframe(show.sort_values(["Horizon (days)", "MAE (₹)"]).style.format({
        "MAE (₹)": "{:,.0f}", "MAPE %": "{:.2f}", "80% band coverage": "{:.0%}",
        "Skill vs naive": "{:+.0%}"}), hide_index=True, width="stretch")
    st.caption("Skill > 0 means the model beat the naive 'price stays the same' "
               "forecast. HOLD is only ever suggested when skill ≥ "
               f"{config.MIN_SKILL:.0%} and the expected rise ≥ {config.HOLD_THRESHOLD:.0%}.")

# ---------- all signals ----------
st.subheader("All markets")
if not signals.empty:
    t = signals[["crop", "market", "district", "as_of", "last_price", "forecast_price",
                 "expected_change", "best_model", "skill", "signal"]].copy()
    st.dataframe(t.style.format({"last_price": "₹{:,.0f}", "forecast_price": "₹{:,.0f}",
                                 "expected_change": "{:+.1%}", "skill": "{:+.0%}"}),
                 hide_index=True, width="stretch")

with st.expander("Data quality: what the cleaning step fixed"):
    if "cleaning_report" in d:
        st.dataframe(d["cleaning_report"], hide_index=True)
    if "run_info" in d:
        st.dataframe(d["run_info"], hide_index=True)

st.caption("Forecasts can be wrong. This is a learning project, not financial advice.")
