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
        self.responses, self.calls = list(responses), 0

    def get(self, url, params, timeout):
        self.calls += 1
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


def test_import_csv_real_format(tmp_path):
    f = tmp_path / "wardha.csv"
    f.write_text("﻿" + REAL_CSV, encoding="utf-8")       # Excel-style BOM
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


# ---------- signal ----------
def test_decide_rules():
    assert decide(7000, 7500, "lightgbm", 0.20)[0] == "HOLD"
    assert decide(7000, 7500, "naive", 0.0)[0] == "SELL"        # no proven model
    assert decide(7000, 7500, "lightgbm", 0.01)[0] == "SELL"    # skill too small
    assert decide(7000, 7100, "lightgbm", 0.20)[0] == "SELL"    # gain < holding cost
    assert decide(7000, 6500, "lightgbm", 0.20)[0] == "SELL"
