import sqlite3

import numpy as np
import pandas as pd
import pytest
import requests

from mandi import api, clean, config, db, ingest
from mandi.backtest import run_backtest, summarize
from mandi.forecast import decide
from mandi.models import LightGBM, Naive

NOW = "2026-12-04T00:00:00+00:00"


def raw_row(**kw):
    base = {"Arrival_Date": "03/12/2026", "State": "Maharashtra", "District": "Wardha",
            "Market": "Wardha", "Commodity": "Cotton", "Variety": "Other",
            "Grade": "FAQ", "Min_Price": "7000", "Max_Price": "7400",
            "Modal_Price": "7200"}
    base.update(kw)
    return base


# ---------- ingest ----------
def test_normalize_handles_field_name_variants_and_dates():
    r = ingest.normalize_record({"arrival_date": "2026-12-03", "market": " Arvi ",
                                 "commodity": "Soyabean", "Modal_x0020_Price": "4,550"}, NOW)
    assert r["arrival_date"] == "2026-12-03"
    assert r["market"] == "Arvi"
    assert r["modal_price"] == 4550.0


def test_normalize_rejects_unusable_record():
    assert ingest.normalize_record({"Market": "Wardha"}, NOW) is None


def test_upsert_is_idempotent(tmp_path):
    conn = db.connect(tmp_path / "t.db")
    row = ingest.normalize_record(raw_row(), NOW)
    db.upsert_raw(conn, [row])
    db.upsert_raw(conn, [dict(row, modal_price=7300.0)])   # same key, corrected price
    rows = conn.execute("SELECT modal_price FROM raw_prices").fetchall()
    assert rows == [(7300.0,)]


# ---------- api ----------
class FakeResp:
    def __init__(self, status, body=None):
        self.status_code, self._body, self.text = status, body or {}, "err"

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, responses):
        self.responses, self.calls, self.headers = list(responses), 0, []

    def get(self, url, params, timeout, headers=None):
        self.calls += 1
        self.headers.append(headers or {})
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def test_client_retries_then_succeeds():
    s = FakeSession([FakeResp(502), requests.Timeout("timed out"),
                     FakeResp(200, {"records": [{"a": 1}]})])
    c = api.DataGovClient("SECRET", session=s, backoff=0, pause=0)
    assert list(c.iter_records({"State": "Maharashtra"})) == [{"a": 1}]
    assert s.calls == 3


def test_client_does_not_send_the_python_requests_user_agent():
    # The gateway answers "python-requests/x.y" with a slow 502 (BUILD_LOG 2026-12-11).
    s = FakeSession([FakeResp(200, {"records": []})])
    c = api.DataGovClient("SECRET", session=s, backoff=0, pause=0)
    list(c.iter_records({}))
    ua = s.headers[0].get("User-Agent", "")
    assert ua and "python-requests" not in ua


def test_client_paginates():
    page = [{"i": i} for i in range(config.PAGE_SIZE)]
    s = FakeSession([FakeResp(200, {"records": page}), FakeResp(200, {"records": [{"i": -1}]})])
    c = api.DataGovClient("SECRET", session=s, backoff=0, pause=0)
    assert len(list(c.iter_records({}))) == config.PAGE_SIZE + 1


def test_errors_never_contain_the_key():
    s = FakeSession([requests.ConnectionError("https://x?api-key=SECRET failed")] * 2)
    c = api.DataGovClient("SECRET", session=s, max_attempts=2, backoff=0, pause=0)
    with pytest.raises(api.ApiError) as e:
        list(c.iter_records({}))
    assert "SECRET" not in str(e.value)


def test_circuit_breaker_stops_when_api_is_down(tmp_path):
    conn = db.connect(tmp_path / "t.db")
    s = FakeSession([FakeResp(502)] * 100)
    c = api.DataGovClient("SECRET", session=s, max_attempts=1, backoff=0, pause=0)
    stats = ingest.daily(c, conn, days=7)
    assert stats["failed"] == ingest.BREAKER_FAILURES
    assert stats["skipped"] == 7 * len(config.DISTRICTS) - ingest.BREAKER_FAILURES
    assert s.calls == ingest.BREAKER_FAILURES


# ---------- clean ----------
def frame(rows):
    df = pd.DataFrame([ingest.normalize_record(r, NOW) for r in rows])
    return df


def test_crop_and_market_canonicalisation():
    assert clean.canonical_crop("Arhar(Tur/Red Gram)(Whole)") == "tur"
    assert clean.canonical_crop("Arhar (Tur/Red Gram)(Whole)") == "tur"
    assert clean.canonical_crop("Onion") is None
    assert clean.canonical_market("  HINGANGHAT  APMC ") == "Hinganghat"


def test_market_spellings_from_real_data_collapse():
    # Every left-hand name below was seen in the 2026-12-05 CSV downloads.
    same = {
        "Amravati": ["Amarawati", "APMC Amarawati", "Amarawati APMC"],
        "Sindi(Selu)": ["Sindi(Selu)", "Sindi (Selu)", "Sindi(Selu) APMC",
                        "APMC SINDI BRANCH SELOO"],
        "Yavatmal": ["Yeotmal", "APMC Yavatmal", "Yeotmal APMC"],
        "Katol": ["Agriculture Produce Market Committee Katol", "APMC Katol"],
        "Bori Arab": ["APMC APMC Bori Arab"],
        "Kisan Market Yard": ["Kisan Market Yard, Tal Pusad, Dist Yeotmal",
                              "KISAN MARKET YARD"],
    }
    for canon, names in same.items():
        assert {clean.canonical_market(n) for n in names} == {canon}, canon
    # Different markets that report on the same days must stay apart.
    assert clean.canonical_market("APMC Sindi") == "Sindi"
    assert clean.canonical_market("Ashti(Karanja) APMC") == "Ashti(Karanja)"


def test_clean_fixes_units_swaps_and_drops_bad_rows():
    rows = [raw_row(Modal_Price="72", Min_Price="70", Max_Price="74"),  # per kg
            raw_row(Market="Arvi", Min_Price="7400", Max_Price="7000"),  # swapped
            raw_row(Market="Pulgaon", Modal_Price="0"),                   # missing
            raw_row(Market="Sindi", Modal_Price="720000"),                # garbage
            raw_row(Commodity="Onion")]
    out, rep = clean.clean_raw(frame(rows))
    markets = out[out["market"] != config.REGION_MARKET].set_index("market")
    assert markets.loc["Wardha", "modal_price"] == 7200
    assert markets.loc["Arvi", "min_price"] == 7000
    assert "Pulgaon" not in markets.index and "Sindi" not in markets.index
    assert rep["fixed_per_kg_units"] == 1 and rep["fixed_min_max_swapped"] == 1
    assert rep["dropped_other_commodity"] == 1


def test_outlier_filter_only_looks_backwards():
    days = pd.date_range("2026-01-01", periods=30)
    rows = [raw_row(Arrival_Date=d.strftime("%d/%m/%Y"), Modal_Price="7000",
                    Min_Price="6900", Max_Price="7100") for d in days]
    rows[20]["Modal_Price"] = "14000"                     # an extra digit-ish typo
    out, rep = clean.clean_raw(frame(rows))
    assert rep["dropped_outliers"] == 1
    assert out["modal_price"].max() == 7000


# ---------- models / backtest ----------
def series(n=400, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2025-01-01", periods=n, freq="D")
    return pd.Series(7000 * np.exp(np.cumsum(rng.normal(0, 0.01, n))), index=idx)


def test_backtest_never_trains_on_the_future():
    s = series()
    seen = []

    class Spy(Naive):
        def fit(self, train):
            seen.append(train.index[-1])
            return super().fit(train)

    bt = run_backtest(s, {"naive": Spy}, horizons=[7], folds=5, step=10)
    for cutoff in bt["cutoff"].unique():
        assert cutoff in seen
    assert max(seen) <= s.index[-1] - pd.Timedelta(days=7)


def test_lightgbm_lags_are_calendar_days_across_seasonal_gaps():
    # A market that closes for 90 days (off-season). The first day after the gap
    # must NOT get a "7-day return" computed against a price from 3 months ago.
    s = series(400)
    gappy = pd.concat([s.iloc[:200], s.iloc[290:]])
    m = LightGBM().fit(gappy)
    reopen = s.index[290]
    assert np.isnan(m.feats.loc[reopen, "ret_7"])
    assert not np.isnan(m.feats.loc[reopen + pd.Timedelta(days=30), "ret_28"])
    pred = m.predict([7])[7]
    assert pred[1] <= pred[0] <= pred[2]


def test_lightgbm_does_not_silently_become_naive_after_a_gap():
    # Market reopened 30 days ago: the 90-day feature can't be computed yet.
    # LightGBM must still forecast (it handles NaN), not copy the last price.
    s = series(500)
    gappy = pd.concat([s.iloc[:400], s.iloc[470:]])
    m = LightGBM().fit(gappy)
    assert np.isnan(m.feats.iloc[-1]["dev_90"])
    yhat = m.predict([14])[14][0]
    assert yhat != pytest.approx(float(gappy.iloc[-1]), rel=1e-9)


def test_old_prices_are_not_out_of_range():
    # Real 2006 cotton traded near Rs 1,900 (median); it must survive cleaning.
    rows = [raw_row(Arrival_Date=f"{d:02d}/03/2006", Modal_Price="1900",
                    Min_Price="1850", Max_Price="1950") for d in range(1, 21)]
    out, rep = clean.clean_raw(frame(rows))
    assert rep["dropped_out_of_range"] == 0
    assert (out["modal_price"] == 1900).all()


def test_naive_skill_is_zero_and_lightgbm_runs():
    s = series()
    summ = summarize(run_backtest(s, {"naive": Naive, "lightgbm": LightGBM},
                                  horizons=[7, 14], folds=3, step=14))
    naive = summ[summ["model"] == "naive"]
    assert np.allclose(naive["skill"], 0)
    assert set(summ["model"]) == {"naive", "lightgbm"}
    pred = LightGBM().fit(s).predict([7])[7]
    assert pred[1] <= pred[0] <= pred[2]


# ---------- CSV import (real format, copied from the data.gov.in preview 2026-12-05) ----------
REAL_CSV = """Arrival Date,Commodity,Commodity Code,District,Grade,Market,Max Price,Min Price,Modal Price,State,Variety
01/08/2026,Red gram/Arhar/Tur(whole),49,Wardha,Non-FAQ,APMC Arvi,7850,6500,7400,Maharashtra,Other
05/08/2026,Red gram/Arhar/Tur(whole),49,Wardha,Non-FAQ,APMC Arvi,7820,6500,7400,Maharashtra,Other
01/08/2026,Bengal Gram(Gram)(Whole),6,Wardha,FAQ,APMC Arvi,6150,5890,5900,Maharashtra,Other
"""


# The *downloaded* file differs from the preview: underscored headers and
# trailing spaces in market names ("APMC Arvi "). Both must load identically.
DOWNLOADED_CSV = (REAL_CSV.replace("Arrival Date", "Arrival_Date")
                  .replace("Commodity Code", "Commodity_Code")
                  .replace("Max Price", "Max_Price").replace("Min Price", "Min_Price")
                  .replace("Modal Price", "Modal_Price").replace("APMC Arvi,", "APMC Arvi ,"))


@pytest.mark.parametrize("text", [REAL_CSV, DOWNLOADED_CSV], ids=["preview", "download"])
def test_import_csv_real_format(tmp_path, text):
    f = tmp_path / "wardha.csv"
    f.write_text("﻿" + text, encoding="utf-8")       # Excel-style BOM
    conn = db.connect(tmp_path / "t.db")
    stats = ingest.import_csv(conn, f)
    assert stats == {"records": 3, "kept": 2}                  # Bengal gram dropped
    raw = db.read_table(conn, "raw_prices")
    assert set(raw["arrival_date"]) == {"2026-08-01", "2026-08-05"}
    assert raw["modal_price"].tolist() == [7400.0, 7400.0]
    out, _ = clean.clean_raw(raw)
    assert set(out["market"]) == {"Arvi", config.REGION_MARKET}  # "APMC " stripped
    assert set(out["crop"]) == {"tur"}
    assert ingest.import_csv(conn, f)["kept"] == 2              # re-import: no duplicates
    assert len(db.read_table(conn, "raw_prices")) == 2


# ---------- whole pipeline ----------
def test_transform_on_empty_database_does_not_crash(tmp_path):
    # The first scheduled run may happen while the API is down: no raw rows at all.
    from mandi import pipeline
    assert pipeline.main(["transform", "--db", str(tmp_path / "empty.db")]) == 0
    conn = sqlite3.connect(tmp_path / "empty.db")
    assert db.read_table(conn, "signals").empty


def test_publish_writes_small_text_files(tmp_path):
    from mandi import report
    conn = db.connect(tmp_path / "m.db")
    db.replace_table(conn, "signals", pd.DataFrame(
        [{"crop": "cotton", "market": "Wardha", "signal": "SELL", "last_price": 7200.0}]))
    db.replace_table(conn, "backtest", pd.DataFrame(
        [{"crop": "cotton", "market": "Wardha", "model": "naive", "horizon": 14,
          "mae": 100.0, "mape": 1.4, "coverage": 0.0, "n": 24, "skill": 0.0}]))
    db.replace_table(conn, "cleaning_report", pd.DataFrame({"key": ["raw_rows"], "value": ["1"]}))
    db.replace_table(conn, "prices_clean", pd.DataFrame(
        {"date": ["2020-01-01", "2026-12-01"], "crop": "cotton", "district": "Wardha",
         "market": "Wardha", "modal_price": [5000.0, 7200.0], "min_price": 0.0,
         "max_price": 0.0, "n_rows": 1}))
    conn.close()
    out = tmp_path / "published"
    names = {p.name for p in report.publish(tmp_path / "m.db", out)}
    assert names == {"signals.csv", "backtest.csv", "cleaning_report.csv", "prices.csv",
                     "summary.md"}                                 # missing tables skipped
    prices = pd.read_csv(out / "prices.csv")                       # what the hosted app charts
    assert prices["date"].tolist() == ["2026-12-01"]               # only the last 3 years
    assert prices.columns.tolist() == report.PRICE_COLUMNS
    assert "SELL" in (out / "signals.csv").read_text()
    assert "| cotton | 14d | naive |" in (out / "summary.md").read_text(encoding="utf-8")


def test_parallel_run_matches_serial():
    from mandi import forecast
    frames = []
    for i, market in enumerate(["Wardha", "Arvi"]):
        s = series(300, seed=i)
        frames.append(pd.DataFrame({"date": s.index, "crop": "cotton", "market": market,
                                    "district": "Wardha", "modal_price": s.to_numpy()}))
    clean_df = pd.concat(frames, ignore_index=True)
    serial = forecast.run(clean_df, use_prophet=False, verbose=False, n_jobs=1)
    parallel = forecast.run(clean_df, use_prophet=False, verbose=False, n_jobs=2)
    for a, b in zip(serial, parallel):
        pd.testing.assert_frame_equal(a, b)
    assert len(serial[2]) == 2                      # one signal per series


def test_model_is_judged_on_cutoffs_it_was_not_picked_on():
    # "lucky" is great on the 2 older cutoffs and bad on the 2 newer ones. Picked
    # and scored on the same cutoffs it would look proven; held out, it is not.
    from mandi.backtest import split_cutoffs, summarize_split
    from mandi.forecast import choose_model
    cut = pd.to_datetime(["2026-01-01", "2026-01-15", "2026-02-01", "2026-02-15"])
    rows = []
    for i, c in enumerate(cut):
        rows.append({"model": "naive", "horizon": 14, "cutoff": c,
                     "yhat": 7100.0, "lo": 0, "hi": 1e9, "actual": 7000.0})
        err = 10.0 if i < 2 else 300.0
        rows.append({"model": "lucky", "horizon": 14, "cutoff": c,
                     "yhat": 7000.0 + err, "lo": 0, "hi": 1e9, "actual": 7000.0})
    bt = pd.DataFrame(rows)
    select, test = split_cutoffs(bt)
    assert select["cutoff"].max() < test["cutoff"].min()          # older picks, newer scores
    summ = summarize_split(bt)
    best, honest = choose_model(summ, 14)
    assert best["model"] == "lucky"                               # chosen on the old half
    assert best["skill_select"] == pytest.approx(0.9)             # looked 90 % better...
    assert honest == pytest.approx(-2.0)                          # ...but is 200 % worse
    assert decide(7000, 7500, best["model"], honest)[0] == "SELL"


def test_alert_is_one_line_per_crop_plus_holds():
    from mandi import alerts
    def row(crop, market, price, signal="SELL", days_old=0, district="Wardha"):
        return {"crop": crop, "market": market, "district": district, "signal": signal,
                "as_of": pd.Timestamp("2026-12-04") - pd.Timedelta(days=days_old),
                "last_price": price, "forecast_price": price * 1.05, "horizon": 14,
                "expected_change": 0.05, "skill": 0.12, "best_model": "lightgbm",
                "reason": "x"}
    sig = pd.DataFrame([
        row("cotton", "Wardha", 9275), row("cotton", "Ashti", 9350, "HOLD"),
        row("cotton", "Arvi", 9900, days_old=40),           # stale: not "best today"
        row("cotton", "Akola", 9999, district="Akola"),     # other district: left out
        row("tur", "Arvi", 9500)])
    msg = alerts.build_message(sig)
    assert "<b>Cotton</b>: ₹9,275 at Wardha · best Ashti ₹9,350 · 🟡 wait at 1 of 3" in msg
    assert "<b>Tur</b>: ₹9,500 typical · best Arvi ₹9,500 · 🟢 sell now" in msg
    assert "• Cotton · Ashti: ₹9,350 → ₹9,818 (+5.0%)" in msg
    assert "Akola" not in msg and "9,900" not in msg
    assert len(msg) < 4096                                  # Telegram's message limit


def test_bot_commands_subscribe_reply_and_unsubscribe():
    from mandi import bot
    alert = lambda: "ALERT"                                       # noqa: E731
    replies, subs = bot.handle("/start", "42", "Asha", {}, alert)
    assert subs == {"42": "Asha"} and replies[1] == "ALERT" and "Asha" in replies[0]
    replies, subs2 = bot.handle("/today@wardha_mandi_bot", "42", "Asha", subs, alert)
    assert replies == ["ALERT"] and subs2 == subs                # menu form works too
    replies, subs3 = bot.handle("hello", "42", "Asha", subs, alert)
    assert "/today" in replies[0] and subs3 == subs              # anything else: help
    replies, subs4 = bot.handle("/stop", "42", "Asha", subs, alert)
    assert subs4 == {} and "no more" in replies[0]
    replies, _ = bot.handle("/start", "<b>", "<b>x</b>", {}, alert)
    assert "<b>x</b>" not in replies[0]                          # names are HTML-escaped


def test_subscribers_file_and_recipients(tmp_path):
    from mandi import alerts
    path = tmp_path / "subs.json"
    assert alerts.load_subscribers(path) == {}                   # missing file: nobody
    alerts.save_subscribers({"7": "Ravi", "1": "Owner"}, path)
    assert alerts.load_subscribers(path) == {"7": "Ravi", "1": "Owner"}
    assert alerts.recipients("1", alerts.load_subscribers(path)) == ["1", "7"]   # no duplicates
    path.write_text("{broken", encoding="utf-8")
    assert alerts.load_subscribers(path) == {}                   # corrupt file doesn't crash


# ---------- signal ----------
def test_decide_rules():
    assert decide(7000, 7500, "lightgbm", 0.20)[0] == "HOLD"
    assert decide(7000, 7500, "naive", 0.0)[0] == "SELL"        # no proven model
    assert decide(7000, 7500, "lightgbm", 0.01)[0] == "SELL"    # skill too small
    assert decide(7000, 7100, "lightgbm", 0.20)[0] == "SELL"    # gain < holding cost
    assert decide(7000, 6500, "lightgbm", 0.20)[0] == "SELL"
