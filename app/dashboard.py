"""Streamlit dashboard.  Run:  streamlit run app/dashboard.py

Built for a farmer first: the decision in plain words at the top, then the
evidence (price chart, nearby markets, how good the forecasts have been) for
anyone who wants to check it.
"""

import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mandi import config  # noqa: E402

st.set_page_config(page_title="Mandi Price Intelligence", page_icon="🌾", layout="wide")

# ---------------------------------------------------------------- vocabulary
CROP_LABEL = {"cotton": "Cotton (कापूस)", "soybean": "Soybean (सोयाबीन)",
              "tur": "Tur / Arhar (तूर)"}
MODEL_LABEL = {"naive": "Price stays the same (baseline)",
               "moving_avg_7": "7-day average",
               "lightgbm": "Machine learning (LightGBM)",
               "prophet": "Seasonal trend (Prophet)"}
REGION_LABEL = "All Vidarbha (typical price)"
RANGES = {"1 month": 30, "3 months": 91, "6 months": 182, "1 year": 365,
          "3 years": 1095, "All": None}

# Colour palette: light and dark steps of the same hues (checked for colour-blind contrast).
# Colour follows the market, never its rank: slot 1 is always "your market".
DARK = getattr(getattr(st.context, "theme", None), "type", "light") == "dark"
SERIES = (["#338ced", "#e76624", "#00a888", "#9887ef"] if DARK
          else ["#257de0", "#f47230", "#00b894", "#6a4ce2"])
POS, NEG = ("#338ced", "#eb6263") if DARK else ("#257de0", "#ec4647")
MUTED = "#9c9c9c" if DARK else "#8a8a8a"


def inr(x: float) -> str:
    """₹ with Indian digit grouping: 123456 -> ₹1,23,456."""
    if pd.isna(x):
        return "–"
    s = str(int(round(abs(x))))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        s = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", head) + "," + tail
    return ("−" if x < 0 else "") + "₹" + s


def nice_date(d) -> str:
    return pd.Timestamp(d).strftime("%-d %b %Y") if sys.platform != "win32" \
        else pd.Timestamp(d).strftime("%#d %b %Y")


def market_label(m: str) -> str:
    return REGION_LABEL if m == config.REGION_MARKET else m


HELD_OUT = "in the last 6 months of tests (which weren't used to choose it)"


def trust(skill: float, model: str) -> tuple[str, str]:
    """Plain-language track record of the chosen model on this market, measured
    on backtests that were NOT used to choose it (no winner's curse)."""
    if model == "naive":
        return "None", ("No forecasting method has beaten simply assuming today's price "
                        "stays the same here. Treat any prediction as a guess.")
    if skill <= 0:
        return "None", ("The chosen method did no better than assuming today's price "
                        f"stays the same {HELD_OUT}. Treat any prediction as a guess.")
    if skill < config.MIN_SKILL:
        return "Weak", (f"The chosen method was only {skill:.0%} more accurate than "
                        f"assuming today's price stays the same, {HELD_OUT}.")
    if skill < 0.10:
        return "Some", (f"The chosen method was {skill:.0%} more accurate than assuming "
                        f"today's price stays the same, {HELD_OUT}.")
    return "Good", (f"The chosen method was {skill:.0%} more accurate than assuming "
                    f"today's price stays the same, {HELD_OUT}.")


def advice(sig: pd.Series) -> tuple[str, str]:
    """(headline, one-sentence reason) in farmer's words; same rule as decide()."""
    ch, skill, model = sig["expected_change"], sig["skill"], sig["best_model"]
    if sig["signal"] == "HOLD":
        return ("Consider waiting 2 weeks",
                f"Prices are expected to rise about {ch:.0%}, more than the "
                "~3 % it costs to store the crop, and forecasts for this market "
                "have a good track record.")
    if model == "naive" or skill < config.MIN_SKILL:
        return ("Sell now",
                "Prices here are hard to predict. Our forecasts haven't done better "
                "than assuming today's price, so waiting would be a gamble.")
    if ch <= -config.HOLD_THRESHOLD:
        return ("Sell now", f"Prices are expected to fall about {-ch:.0%} over the "
                            "next 2 weeks.")
    if abs(ch) < 0.005:
        return ("Sell now", "Prices are expected to stay about the same over the next "
                            "2 weeks, so storing the crop would only cost you money.")
    return ("Sell now", f"Only a {ch:+.1%} change is expected: less than the ~3 % "
                        "it costs to store the crop for 2 weeks.")


# ---------------------------------------------------------------- data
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
        d = {n: pd.read_sql(f"SELECT * FROM {n}", c) for n in names
             if n in ("prices_clean", "forecasts", "backtest", "signals",
                      "cleaning_report", "run_info")}
    d["prices_clean"]["date"] = pd.to_datetime(d["prices_clean"]["date"])
    for t, cols in (("signals", ["as_of"]), ("forecasts", ["as_of", "target_date"])):
        if t in d:
            for col in cols:
                d[t][col] = pd.to_datetime(d[t][col])
    return d


@st.cache_data(ttl=600)
def load_published(folder: str, _mtime: float) -> dict[str, pd.DataFrame]:
    """Same tables as load(), from the small CSVs the daily job publishes to
    data/published/ (what the hosted app reads: it has no database)."""
    d = {}
    for f in Path(folder).glob("*.csv"):
        name = "prices_clean" if f.stem == "prices" else f.stem
        d[name] = pd.read_csv(f)
    d["prices_clean"]["date"] = pd.to_datetime(d["prices_clean"]["date"])
    for t, cols in (("signals", ["as_of"]), ("forecasts", ["as_of", "target_date"])):
        if t in d:
            for col in cols:
                d[t][col] = pd.to_datetime(d[t][col])
    return d


PUBLISHED = config.DATA_DIR / "published"
sources = {}
if has_data(config.DB_PATH):
    sources["Real prices (data.gov.in)"] = config.DB_PATH
if (PUBLISHED / "prices.csv").exists() and (PUBLISHED / "signals.csv").exists():
    sources["Real prices (published daily)" if not sources
            else "Published results (as on GitHub)"] = PUBLISHED
if has_data(config.DEMO_DB_PATH):
    sources["Synthetic demo"] = config.DEMO_DB_PATH
if not sources:
    st.error("No data yet. Run `python -m mandi.pipeline import-csv data\\import` (or "
             "`backfill`), then `python -m mandi.pipeline transform`.")
    st.stop()

with st.sidebar:
    st.markdown("### 🌾 Mandi Price Intelligence")
    st.caption("Should you sell today, or wait two weeks? Daily advice from "
               "government mandi prices, with the evidence behind it.")
    src_name = st.radio("Data", list(sources), help="The demo uses made-up prices.")
    st.divider()
    st.markdown("**How to use**\n1. Pick your crop and market.\n2. Read the advice.\n"
                "3. Try the calculator with your own quantity.\n4. Check the other tabs "
                "if you want to see why.")
    st.divider()
    st.caption("A learning project, not financial advice. Prices: Agmarknet via "
               "data.gov.in, in ₹ per quintal (100 kg).")

path = sources[src_name]
if path.is_dir():
    d = load_published(str(path), (path / "signals.csv").stat().st_mtime)
else:
    d = load(str(path), path.stat().st_mtime)
prices = d["prices_clean"]
signals = d.get("signals", pd.DataFrame())
fc = d.get("forecasts", pd.DataFrame())
bt = d.get("backtest", pd.DataFrame())
run_info = dict(zip(d["run_info"]["key"], d["run_info"]["value"])) if "run_info" in d else {}
if signals.empty:
    st.warning("Prices are loaded but no forecasts yet. Run "
               "`python -m mandi.pipeline transform`.")
    st.stop()
latest_day = prices["date"].max()

# ---------------------------------------------------------------- header + pickers
st.title("Should I sell today, or wait?")
st.caption(f"Prices up to **{nice_date(latest_day)}** · advice refreshed "
           f"{run_info.get('transformed_at', '?')[:16].replace('T', ' ')} UTC · "
           f"{len(signals)} crop-market pairs tracked across 6 Vidarbha districts")
if path == config.DEMO_DB_PATH:
    st.warning("⚠️ **Demo mode: these prices are made up.** Use it to explore, "
               "never for real decisions.")

crops = [c for c in CROP_LABEL if c in set(signals["crop"])]
c1, c2 = st.columns([3, 2])
with c1:
    crop = st.segmented_control("Your crop", crops, format_func=lambda c: CROP_LABEL[c],
                                default=crops[0], key="crop") or crops[0]

crop_sig = signals[signals["crop"] == crop]
dist_of = dict(zip(crop_sig["market"], crop_sig["district"]))
home = [m for m in crop_sig["market"] if dist_of.get(m) == config.HOME_DISTRICT]
options = ([config.REGION_MARKET] if config.REGION_MARKET in dist_of else []) + \
    sorted(home) + sorted(m for m in dist_of if m not in home and m != config.REGION_MARKET)
if st.session_state.get("market") not in options:
    st.session_state["market"] = config.HOME_DISTRICT if config.HOME_DISTRICT in options \
        else options[0]
with c2:
    market = st.selectbox(
        "Your market", options, key="market",
        format_func=lambda m: market_label(m) if m == config.REGION_MARKET
        else f"{m}  ·  {dist_of.get(m, '')} district",
        help="Type to search. Markets are listed if they reported recently enough "
             "to forecast.")

sig = crop_sig[crop_sig["market"] == market].iloc[0]
f_all = fc[(fc["crop"] == crop) & (fc["market"] == market)] if not fc.empty else fc
best14 = f_all[(f_all["model"] == sig["best_model"])
               & (f_all["horizon"] == config.SIGNAL_HORIZON)]
lo14, hi14 = (best14["lo"].iloc[0], best14["hi"].iloc[0]) if len(best14) else (None, None)

def forecast_path(m: str, model: str) -> pd.DataFrame:
    """One row per future day for market m: from its last real price to the
    14-day forecast, straight lines between the model's 7- and 14-day points
    (so hovering any future day reads a value). Falls back to the market's
    best model if the chosen one didn't run there (e.g. Prophet)."""
    s = crop_sig[crop_sig["market"] == m]
    f = fc[(fc["crop"] == crop) & (fc["market"] == m)] if not fc.empty else fc
    if s.empty or f.empty:
        return pd.DataFrame()
    s = s.iloc[0]
    if model not in set(f["model"]):
        model = s["best_model"]
    f = f[f["model"] == model].sort_values("horizon")
    pts = pd.DataFrame({"date": [s["as_of"]] + list(f["target_date"]),
                        "yhat": [s["last_price"]] + list(f["yhat"]),
                        "lo": [s["last_price"]] + list(f["lo"]),
                        "hi": [s["last_price"]] + list(f["hi"])}).set_index("date")
    daily = pts.resample("D").mean().interpolate("time")
    daily["step"] = (daily.index - s["as_of"]).days
    daily["key"] = daily.index.isin(pts.index[1:])      # the real 7/14-day points
    return daily.reset_index()


def _dt(t) -> alt.DateTime:
    t = pd.Timestamp(t)
    return alt.DateTime(year=t.year, month=t.month, date=t.day)


def price_chart(markets: list, days_back, model: str, show_fc: bool = True,
                height: int = 420) -> alt.LayerChart:
    """Past prices as solid lines, the next 14 days as a shaded 'future' zone with
    dashed forecast lines (and the likely range for your market). Hover anywhere,
    past or future, to read every market's price that day."""
    labels = {m: market_label(m).replace(".", "") for m in markets}
    domain = [labels[m] for m in markets]
    color = alt.Scale(domain=domain, range=SERIES[:len(domain)])
    legend = alt.Legend(orient="top", title=None, symbolType="stroke",
                        symbolStrokeWidth=3, symbolOpacity=1) if len(markets) > 1 else None

    hist = prices[(prices["crop"] == crop) & prices["market"].isin(markets)].copy()
    start = latest_day - pd.Timedelta(days=days_back) if days_back else hist["date"].min()
    hist = hist[hist["date"] >= start]
    hist["series"] = hist["market"].map(labels)
    hist = hist.rename(columns={"modal_price": "price"})[["date", "series", "price"]]
    # Break the line where a market went quiet for over a week (off-season):
    # a straight line across a 4-month gap would draw prices that never existed.
    hist = hist.sort_values(["series", "date"])
    hist["seg"] = hist.groupby("series")["date"].diff().gt(pd.Timedelta(days=7)) \
        .groupby(hist["series"]).cumsum()

    fut = pd.DataFrame(columns=["date", "yhat", "lo", "hi", "step", "key", "series"])
    if show_fc:
        paths = []
        for m in markets:
            p = forecast_path(m, model)
            if len(p):
                p["series"] = labels[m]
                paths.append(p)
        if paths:
            fut = pd.concat(paths, ignore_index=True)
    end = latest_day + pd.Timedelta(days=config.SIGNAL_HORIZON)
    if len(fut):
        end = max(end, fut["date"].max())
    span = end - start
    right = end + max(pd.Timedelta(days=1), span * 0.02)

    short = span <= pd.Timedelta(days=200)
    x = alt.X("date:T", title=None,
              scale=alt.Scale(domain=[_dt(start), _dt(right)]),
              axis=alt.Axis(format="%d %b" if short else "%b %Y", grid=False,
                            tickCount=8, labelOverlap=True))
    y = alt.Y("price:Q", title="₹ per quintal", scale=alt.Scale(zero=False),
              axis=alt.Axis(format=",.0f", gridOpacity=0.3))
    hover = alt.selection_point(nearest=True, on="pointerover", fields=["date"],
                                empty=False, clear="pointerout")
    # Shift+wheel zooms; a plain wheel keeps scrolling the page.
    zoom = alt.selection_interval(bind="scales", encodings=["x"],
                                  zoom="wheel![event.shiftKey]")

    # --- the future zone, drawn first so everything sits on top of it
    zone = pd.DataFrame({"a": [latest_day], "b": [end],
                         "t": [f"Next {config.SIGNAL_HORIZON} days (forecast)"],
                         "n": [f"Latest prices · {nice_date(latest_day)}"]})
    zc = alt.Chart(zone)
    layers = []
    if show_fc:
        layers += [
            zc.mark_rect(color=SERIES[0], opacity=0.07, clip=True).encode(x="a:T", x2="b:T"),
            # Anchored at the zone's right edge and growing leftwards, so it is
            # never cut off however narrow the zone is on screen.
            zc.mark_text(align="right", baseline="top", dx=-4, dy=6, fontWeight="bold",
                         color=MUTED, clip=True).encode(x="b:T", y=alt.value(0), text="t:N")]
    layers += [
        zc.mark_rule(color=MUTED, strokeDash=[2, 3]).encode(x="a:T"),
        zc.mark_text(align="right", baseline="top", dx=-6, dy=24 if show_fc else 6,
                     color=MUTED, clip=True).encode(x="a:T", y=alt.value(0), text="n:N")]

    # --- the past
    base = alt.Chart(hist).encode(x=x)
    layers.append(base.mark_line(strokeWidth=2, clip=True).encode(
        y=y, color=alt.Color("series:N", scale=color, legend=legend), detail="seg:N"))

    # --- the future
    if len(fut):
        main = fut[fut["series"] == labels[markets[0]]]
        fb = alt.Chart(fut).encode(x="date:T", color=alt.Color("series:N", scale=color))
        layers += [
            alt.Chart(main).mark_area(opacity=0.2, clip=True).encode(
                x="date:T", y="lo:Q", y2="hi:Q",
                color=alt.Color("series:N", scale=color)),
            fb.mark_line(strokeWidth=2.5, strokeDash=[6, 4], clip=True).encode(y="yhat:Q"),
            alt.Chart(fut[fut["key"]]).mark_point(size=70, filled=True, clip=True).encode(
                x="date:T", y="yhat:Q", color=alt.Color("series:N", scale=color))]
        tip = main[main["key"]].tail(1).copy()
        if len(tip):
            last_real = main["yhat"].iloc[0]
            tip["t"] = tip["yhat"].map(inr) + tip["yhat"].map(
                lambda v: f" ({v / last_real - 1:+.1%})")
            layers.append(alt.Chart(tip).mark_text(
                align="right", dy=-14, fontWeight="bold", fontSize=13, clip=True,
                color=SERIES[0]).encode(x="date:T", y="yhat:Q", text="t:N"))

    # --- hover: one row per day, past and future, each market's price as text
    wide = hist.pivot_table(index="date", columns="series", values="price") \
        .apply(lambda col: col.map(lambda v: "" if pd.isna(v) else inr(v)))
    if len(fut):
        ft = fut[fut["step"] > 0].copy()
        ft["txt"] = ft.apply(lambda r: f"{inr(r['yhat'])} forecast "
                                       f"({inr(r['lo'])}–{inr(r['hi'])})", axis=1)
        wf = ft.pivot_table(index="date", columns="series", values="txt", aggfunc="first")
        wide = wide.reindex(index=wide.index.union(wf.index))
        for col in wf.columns:
            if col not in wide:
                wide[col] = ""
            later = wf.index[wf.index > hist.loc[hist["series"] == col, "date"].max()] \
                if (hist["series"] == col).any() else wf.index
            wide.loc[later, col] = wf.loc[later, col]
    wide = wide.reindex(columns=domain).fillna("") \
        .apply(lambda col: col.replace("", "no report")).reset_index()
    layers.append(alt.Chart(wide).mark_rule(color=MUTED, strokeWidth=1).encode(
        x="date:T",
        opacity=alt.condition(hover, alt.value(0.7), alt.value(0)),
        tooltip=[alt.Tooltip("date:T", title="Date", format="%a %d %b %Y")]
        + [alt.Tooltip(field=lab, type="nominal", title=lab) for lab in domain]
    ).add_params(hover))
    layers.append(base.mark_point(size=70, filled=True, stroke="white", strokeWidth=2,
                                  clip=True).encode(
        y="price:Q", color=alt.Color("series:N", scale=color),
        opacity=alt.condition(hover, alt.value(1), alt.value(0))))
    if len(fut):
        layers.append(alt.Chart(fut[fut["step"] > 0]).mark_point(
            size=70, filled=True, stroke="white", strokeWidth=2, clip=True).encode(
            x="date:T", y="yhat:Q", color=alt.Color("series:N", scale=color),
            opacity=alt.condition(hover, alt.value(1), alt.value(0))))

    return alt.layer(*layers).add_params(zoom).properties(height=height)


tab_advice, tab_chart, tab_compare, tab_acc, tab_about = st.tabs(
    ["📋 Today's advice", "📈 Price chart", "🏪 Compare markets",
     "🎯 How good are the forecasts?", "ℹ️ About the data"])

# ================================================================ 1. advice
with tab_advice:
    head, why = advice(sig)
    level, level_text = trust(sig["skill"], sig["best_model"])
    box = st.warning if sig["signal"] == "HOLD" else st.success
    icon = "⏳" if sig["signal"] == "HOLD" else "✅"
    box(f"## {icon} {head}\n**{crop.title()} at {market_label(market)}.** {why}")

    stale = (latest_day - sig["as_of"]).days
    if stale > 3:
        st.info(f"ℹ️ This market last reported a {crop} price on "
                f"**{nice_date(sig['as_of'])}** ({stale} days before the latest data). "
                "Its advice is based on that day.")

    m1, m2, m3 = st.columns(3)
    m1.metric(f"Price on {nice_date(sig['as_of'])}", inr(sig["last_price"]),
              help="Modal price: the most common price paid that day, ₹ per quintal.")
    m2.metric("Expected in 14 days", inr(sig["forecast_price"]),
              f"{sig['expected_change']:+.1%}", delta_color="normal",
              help=(f"Likely range {inr(lo14)} to {inr(hi14)} (80 % of past forecasts "
                    "landed inside a range like this)." if lo14 else None))
    m3.metric("Forecast track record", level,
              help=level_text + f" Best method here: {MODEL_LABEL.get(sig['best_model'])}.")
    st.caption(f"**Track record: {level}.** {level_text}")

    st.markdown(f"##### Last 6 weeks and the next {config.SIGNAL_HORIZON} days")
    st.altair_chart(price_chart([market], max(45, stale + 30), sig["best_model"], height=280),
                    width="stretch")
    st.caption(f"Forecast by **{MODEL_LABEL.get(sig['best_model'])}**, the method with the "
               "best track record here. Hover the shaded zone to read any future day; "
               "the *Price chart* tab has more history and other markets.")

    # ---- calculator
    st.subheader("🧮 What does it mean for you?")
    q1, q2 = st.columns(2)
    qty = q1.number_input("How many quintals do you have?", min_value=1.0,
                          max_value=10000.0, value=20.0, step=1.0,
                          help="1 quintal = 100 kg.")
    cost_pct = q2.slider("Cost of holding for 2 weeks (% of value)", 0.0, 10.0,
                         config.HOLD_THRESHOLD * 100, 0.5,
                         help="Storage, interest on money you need now, weight loss "
                              "and spoilage risk. 3 % is the project's default.") / 100
    now_val = qty * sig["last_price"]
    hold_cost = now_val * cost_pct
    wait_val = qty * sig["forecast_price"] - hold_cost
    diff = wait_val - now_val
    k1, k2, k3 = st.columns(3)
    k1.metric("Sell today", inr(now_val))
    k2.metric("Wait 14 days (expected, after costs)", inr(wait_val),
              f"{inr(diff)} vs today", delta_color="normal")
    if lo14:
        k3.metric("Wait 14 days: bad case → good case",
                  f"{inr(qty * lo14 - hold_cost)} → {inr(qty * hi14 - hold_cost)}",
                  help="Based on the forecast's 80 % range.")
    if diff > 0 and level in ("None", "Weak"):
        st.caption("The expected number favours waiting, but forecasts for this market "
                   "haven't proven reliable, so the advice stays **sell now**.")
    elif diff <= 0:
        st.caption(f"After {cost_pct:.1%} holding costs, waiting is expected to earn "
                   f"**{inr(-diff)} less** than selling today.")

    # ---- other crops at this market
    others = signals[(signals["market"] == market) & (signals["crop"] != crop)]
    if len(others):
        st.subheader(f"Other crops at {market_label(market)}")
        cols = st.columns(len(others))
        for col, (_, o) in zip(cols, others.iterrows()):
            col.metric(CROP_LABEL.get(o["crop"], o["crop"]),
                       inr(o["last_price"]),
                       ("⏳ Hold" if o["signal"] == "HOLD" else "✅ Sell now")
                       + f" · {o['expected_change']:+.1%}",
                       delta_color="off")

# ================================================================ 2. chart
with tab_chart:
    rng = st.pills("Time range", list(RANGES), default="3 months", key="range") \
        or "3 months"
    b, c = st.columns([3, 2])
    compare = b.multiselect(
        "Compare with (up to 3 markets)", [m for m in options if m != market],
        max_selections=3, format_func=market_label, key="compare",
        placeholder="e.g. Hinganghat, Nagpur…")
    model_opts = [m for m in MODEL_LABEL if m in set(f_all["model"])]
    show_fc = c.toggle("Show 14-day forecast", value=True)
    fc_model = c.selectbox("Forecast method", model_opts,
                           index=model_opts.index(sig["best_model"])
                           if sig["best_model"] in model_opts else 0,
                           format_func=lambda m: MODEL_LABEL[m]
                           + (" ★ best here" if m == sig["best_model"] else ""),
                           disabled=not show_fc)

    st.altair_chart(price_chart([market] + compare, RANGES[rng], fc_model, show_fc),
                    width="stretch")
    st.caption("The **shaded zone on the right is the future**: dashed lines are the forecast "
               "for the next 14 days, the band is its likely range (80 %). Hover anywhere, "
               "past or future, to read prices · **Shift + scroll** to zoom, drag to pan, "
               "double-click to reset · gaps are days a market didn't report.")

# ================================================================ 3. compare
with tab_compare:
    st.markdown(f"#### Where is {crop} fetching the best price?")
    fresh = crop_sig[crop_sig["as_of"] >= latest_day - pd.Timedelta(days=14)].copy()
    districts = sorted(fresh["district"].unique(), key=lambda x: (x == "All", x))
    pick = st.multiselect("Districts", districts, default=districts, key="districts",
                          format_func=lambda x: REGION_LABEL if x == "All" else x)
    fresh = fresh[fresh["district"].isin(pick)]
    if fresh.empty:
        st.write("No market in these districts reported in the last 14 days.")
    else:
        fresh["label"] = fresh["market"].map(market_label)
        fresh["who"] = (fresh["market"] == market).map({True: "Your market",
                                                        False: "Other markets"})
        fresh["advice"] = fresh["signal"].map({"HOLD": "Hold", "SELL": "Sell now"})
        fresh["day"] = fresh["as_of"].dt.strftime("%d %b")
        top = fresh.sort_values("last_price", ascending=False).iloc[0]
        mine = fresh[fresh["market"] == market]
        if len(mine) and top["market"] != market:
            gap = top["last_price"] - mine["last_price"].iloc[0]
            st.info(f"💡 **{market_label(top['market'])}** ({top['district']}) paid "
                    f"**{inr(top['last_price'])}** on {top['day']}: {inr(gap)} per "
                    f"quintal more than {market_label(market)}. Worth it only if the "
                    "extra transport and time cost less than that.")
        pick_sel = alt.selection_point(fields=["market"], name="pick", on="click")
        dots = alt.Chart(fresh).mark_point(filled=True, size=140, stroke="white",
                                            strokeWidth=2).encode(
            y=alt.Y("label:N", sort="-x", title=None,
                    axis=alt.Axis(labelLimit=220)),
            x=alt.X("last_price:Q", title="Latest price, ₹ per quintal",
                    scale=alt.Scale(zero=False), axis=alt.Axis(format=",.0f")),
            color=alt.Color("who:N", scale=alt.Scale(
                domain=["Your market", "Other markets"], range=[SERIES[1], SERIES[0]]),
                legend=alt.Legend(orient="top", title=None, symbolOpacity=1,
                                  symbolSize=120, labelFontSize=13)),
            tooltip=[alt.Tooltip("label:N", title="Market"),
                     alt.Tooltip("district:N", title="District"),
                     alt.Tooltip("last_price:Q", title="Price (₹/q)", format=",.0f"),
                     alt.Tooltip("day:N", title="Reported on"),
                     alt.Tooltip("advice:N", title="Advice")]).add_params(pick_sel)
        # Dots, not bars: the axis doesn't start at zero (prices differ by a few %),
        # and a bar's length would then exaggerate the gaps.

        def _jump():
            pts = st.session_state["cmp"]["selection"]["pick"]
            if pts and pts[0].get("market") in options:
                st.session_state["market"] = pts[0]["market"]

        st.altair_chart(dots.properties(height=max(220, 24 * len(fresh))),
                        width="stretch", key="cmp", on_select=_jump,
                        selection_mode="pick")
        st.caption("Click a market to switch the whole app to it. Only markets that "
                   "reported in the last 14 days are shown.")

    st.markdown(f"#### Advice for every {crop} market")
    only_hold = st.toggle("Show only markets where waiting is advised")
    t = crop_sig.copy()
    if only_hold:
        t = t[t["signal"] == "HOLD"]
    t = t.assign(
        Market=t["market"].map(market_label), District=t["district"],
        Advice=t["signal"].map({"HOLD": "⏳ Hold", "SELL": "✅ Sell now"}),
        Reported=t["as_of"].dt.date, Price=t["last_price"].round(0),
        Expected=t["forecast_price"].round(0), Change=t["expected_change"] * 100,
        Track=[trust(s, m)[0] for s, m in zip(t["skill"], t["best_model"])])
    st.dataframe(
        t[["Market", "District", "Advice", "Reported", "Price", "Expected", "Change",
           "Track"]].sort_values(["Advice", "Change"], ascending=[True, False]),
        hide_index=True, width="stretch",
        column_config={
            "Price": st.column_config.NumberColumn("Price (₹/q)", format="localized"),
            "Expected": st.column_config.NumberColumn("In 14 days (₹/q)",
                                                      format="localized"),
            "Change": st.column_config.NumberColumn("Change", format="%+.1f%%"),
            "Track": st.column_config.TextColumn(
                "Track record", help="How much better than 'price stays the same' the "
                                     "forecasts were here: None / Weak / Some / Good."),
            "Reported": st.column_config.DateColumn("Last report", format="D MMM")})

# ================================================================ 4. accuracy
with tab_acc:
    b = bt[(bt["crop"] == crop) & (bt["market"] == market)].copy() if not bt.empty else bt
    if b.empty:
        st.write("No backtest for this market.")
    else:
        # Held-out score when available: the method is chosen on the older 12 tests,
        # so only the newer 12 say honestly how good it is.
        held = "skill_test" in b and b["skill_test"].notna().any()
        st.markdown(
            "We pretended to be in the past **24 times over the last year**: each time "
            "we hid everything after that day, made a forecast, then checked it against "
            "what really happened. A good method must beat the simplest guess, "
            "*\"the price stays the same\"*. **Bars to the right beat that guess; bars "
            "to the left did worse.**"
            + ("\n\nThe method is **chosen on the older 12 tests**; the bars show the "
               "**newer 12**, which the choice never saw. (Scoring a method on the same "
               "tests it won would flatter it: the winner is partly just the luckiest.)"
               if held else ""))
        if held:
            b["skill_all"] = b["skill"]
            b["skill"] = b["skill_test"]
        b["Method"] = b["model"].map(MODEL_LABEL) + b["model"].map(
            lambda m: " ★ chosen" if m == sig["best_model"] else "")
        b["Better than baseline"] = b["skill"]
        b["Typical error"] = b["mae"]
        b["Horizon"] = b["horizon"].map(lambda h: f"{h} days ahead")
        b = b[b["model"] != "naive"]
        lim = max(0.1, float(b["skill"].abs().max()) * 1.15)
        for h in sorted(b["horizon"].unique()):
            bh = b[b["horizon"] == h].assign(
                verdict=lambda x: x["skill"].map(
                    lambda s: f"{abs(s):.0%} {'better' if s > 0 else 'worse'}"))
            st.markdown(f"**{h} days ahead**")
            y = alt.Y("Method:N", title=None, sort=sorted(b["Method"].unique(), key=lambda
                      t: list(MODEL_LABEL.values()).index(t.replace(" ★ chosen", ""))),
                      scale=alt.Scale(paddingInner=0.35),
                      axis=alt.Axis(labelLimit=260, labelFontSize=13, ticks=False))
            # Same symmetric domain on both charts: zero sits in the middle, so
            # "right = beat the baseline" is visible even when every bar goes left.
            xs = alt.Scale(domain=[-lim, lim])
            bars = alt.Chart(bh).mark_bar(cornerRadiusEnd=4).encode(
                y=y, x=alt.X("skill:Q", scale=xs, title="← worse than 'price stays the "
                             "same'     |     better →",
                             axis=alt.Axis(format="+%", gridOpacity=0.25)),
                color=alt.condition(alt.datum.skill > 0, alt.value(POS), alt.value(NEG)),
                tooltip=[alt.Tooltip("Method:N"), alt.Tooltip("Horizon:N"),
                         alt.Tooltip("skill:Q", title="vs baseline", format="+.1%"),
                         alt.Tooltip("mae:Q", title="Typical error (₹/q)", format=",.0f"),
                         alt.Tooltip("coverage:Q", title="Range caught the real price",
                                     format=".0%")])
            zero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(
                color=MUTED, strokeWidth=1.5).encode(x=alt.X("x:Q", scale=xs))
            st.altair_chart((bars + zero).properties(height=46 * len(bh) + 20),
                            width="stretch")
            st.caption(" · ".join(f"{r.Method}: **{r.verdict}**"
                                  for r in bh.itertuples()))
        naive_err = bt[(bt["crop"] == crop) & (bt["market"] == market)
                       & (bt["model"] == "naive") & (bt["horizon"] == 14)]["mae"]
        if len(naive_err):
            st.caption(f"For scale: assuming 'price stays the same' was off by "
                       f"**{inr(naive_err.iloc[0])} per quintal** on average, 14 days "
                       "ahead. Across all 121 markets, no method beats it on the "
                       "median, which is why the advice is cautious.")
        with st.expander("Full numbers"):
            show = b[["Method", "horizon", "mae", "mape", "coverage", "skill", "n"]
                     + (["skill_select", "skill_all"] if held else [])]
            st.dataframe(show.sort_values(["horizon", "mae"]), hide_index=True,
                         width="stretch", column_config={
                             "horizon": "Days ahead",
                             "mae": st.column_config.NumberColumn("Avg error (₹/q)",
                                                                  format="%.0f"),
                             "mape": st.column_config.NumberColumn("Avg error %",
                                                                   format="%.2f%%"),
                             "coverage": st.column_config.NumberColumn(
                                 "Range caught real price", format="percent"),
                             "skill": st.column_config.NumberColumn(
                                 "Better than baseline" + (" (newer 12 tests)" if held
                                                           else ""), format="percent"),
                             "skill_select": st.column_config.NumberColumn(
                                 "Older 12 (used to choose)", format="percent"),
                             "skill_all": st.column_config.NumberColumn(
                                 "All 24", format="percent"),
                             "n": "Tests"})

# ================================================================ 5. about
with tab_about:
    rep = dict(zip(d["cleaning_report"]["key"], d["cleaning_report"]["value"])) \
        if "cleaning_report" in d else {}
    num = lambda k: f"{int(float(rep.get(k, 0))):,}"  # noqa: E731
    st.markdown(f"""
**Where the prices come from.** Every APMC mandi reports daily prices to Agmarknet
(Ministry of Agriculture), published on data.gov.in. This app uses cotton, soybean and
tur prices from **Wardha, Nagpur, Amravati, Akola, Chandrapur and Yavatmal** districts,
from 2001 to **{nice_date(latest_day)}**.

**What we cleaned** (government data is messy):
- read **{num('raw_rows')}** price reports;
- fixed **{num('fixed_per_kg_units')}** prices typed per kg instead of per quintal;
- removed **{num('dropped_outliers')}** likely typos (a price far from that market's recent prices);
- removed **{num('dropped_duplicates')}** duplicates and **{num('dropped_out_of_range')}** impossible values;
- merged market names spelled several ways (e.g. *APMC Amarawati* = *Amarawati*).

**How the advice is made.** For each crop and market we try four forecasting methods
and test each one 24 times on the past year. We **choose** the method that did best on
the older 12 tests, then **judge** it only on the newer 12, so a method that just got
lucky can't fool us. The advice is **"wait"** only if, on those newer tests, it beat
*"price stays the same"* by at least {config.MIN_SKILL:.0%} **and** it expects a rise
of at least {config.HOLD_THRESHOLD:.0%} in 14 days (enough to cover storage and
interest). Otherwise: **sell now**.

**Limits.** Over 1–2 weeks, mandi prices are close to unpredictable, so most advice is
"sell now". The modal price is a daily typical price; your lot's quality matters. This is
a student learning project, **not financial advice**.
""")
