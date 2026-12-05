"""Transform: turn messy raw rows into one trustworthy price per (date, crop, market).

Every rule here exists because of a real problem in mandi data:
  * the same crop under several names          -> canonical crop names
  * the same market spelled differently        -> canonical market names
  * prices typed per kg instead of per quintal -> unit repair (x100)
  * min > max, modal outside [min, max]        -> repair ranges
  * typos (an extra zero, a missing digit)     -> trailing-median outlier filter
  * several varieties/grades per day           -> one median price per day
  * no trading on Sundays / holidays           -> bridged later by forward-fill
The outlier filter only looks *backwards* (trailing window) so cleaning never
leaks future prices into the past, which would make backtests look too good.
"""

import re

import numpy as np
import pandas as pd

from . import config

_CROP_LOOKUP = {re.sub(r"\s+", "", n).lower(): crop
                for crop, names in config.CROPS.items() for n in names}


def canonical_crop(commodity: str) -> str | None:
    return _CROP_LOOKUP.get(re.sub(r"\s+", "", str(commodity)).lower())


_APMC = re.compile(r"\b(APMC|Agricultur(?:e|al) Produce Market Committee)\b", re.I)
_ADDRESS_TAIL = re.compile(r",\s*(Tal|Dist)\b.*$", re.I)   # ", Tal Pusad, Dist Yeotmal"
_MARKET_ALIASES = {k.lower(): v for k, v in config.MARKET_ALIASES.items()}


def canonical_market(name: str) -> str:
    """'APMC  Sindi (Selu) ' / 'Sindi(Selu) APMC' / 'SINDI(SELU)' -> 'Sindi(Selu)'.

    Normalise the *form* first (prefixes, address tails, spacing, case), and only
    then apply aliases, so one alias entry covers every spelling of that form.
    (Applying aliases first split Amravati in two: 'Amarawati' matched the alias,
    'APMC Amarawati' did not.)
    """
    s = re.sub(r"\s+", " ", str(name)).strip()
    s = _ADDRESS_TAIL.sub("", s)
    s = _APMC.sub(" ", s)
    s = re.sub(r"\s*\(\s*", "(", s)
    s = re.sub(r"\s*\)", ")", s)
    s = re.sub(r"\s+", " ", s).strip(" ,-")
    if s.isupper() or s.islower():
        s = s.title()
    return _MARKET_ALIASES.get(s.lower(), s)


def clean_raw(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Return (clean daily prices, report of what was fixed/dropped)."""
    report = {"raw_rows": len(raw)}
    cols = ["date", "crop", "district", "market", "modal_price", "min_price",
            "max_price", "n_rows"]
    if raw.empty:
        return pd.DataFrame(columns=cols), report

    df = raw.copy()
    df["crop"] = df["commodity"].map(canonical_crop)
    report["dropped_other_commodity"] = int(df["crop"].isna().sum())
    df = df[df["crop"].notna()].copy()

    df["market"] = df["market"].map(canonical_market)
    df["district"] = df["district"].map(canonical_market)
    df["date"] = pd.to_datetime(df["arrival_date"], errors="coerce")
    for c in ("min_price", "max_price", "modal_price"):
        df[c] = pd.to_numeric(df[c], errors="coerce")

    bad = df["date"].isna() | df["modal_price"].isna() | (df["modal_price"] <= 0)
    report["dropped_missing_or_zero"] = int(bad.sum())
    df = df[~bad].copy()

    # Unit repair: a price ~100x too small was almost certainly entered per kg.
    lo = df["crop"].map(lambda c: config.PLAUSIBLE_RANGE[c][0])
    hi = df["crop"].map(lambda c: config.PLAUSIBLE_RANGE[c][1])
    per_kg = (df["modal_price"] < config.PER_KG_BELOW) & \
             (df["modal_price"] * 100 >= lo) & (df["modal_price"] * 100 <= hi)
    for c in ("min_price", "max_price", "modal_price"):
        df.loc[per_kg, c] = df.loc[per_kg, c] * 100
    report["fixed_per_kg_units"] = int(per_kg.sum())

    out_of_range = (df["modal_price"] < lo) | (df["modal_price"] > hi)
    report["dropped_out_of_range"] = int(out_of_range.sum())
    df = df[~out_of_range].copy()

    # Range repair: keep modal (what farmers actually got) and stretch min/max to fit it.
    df["min_price"] = df["min_price"].where(df["min_price"] > 0)
    df["max_price"] = df["max_price"].where(df["max_price"] > 0)
    swapped = df["min_price"] > df["max_price"]
    df.loc[swapped, ["min_price", "max_price"]] = \
        df.loc[swapped, ["max_price", "min_price"]].to_numpy()
    report["fixed_min_max_swapped"] = int(swapped.sum())
    df["min_price"] = np.fmin(df["min_price"].fillna(df["modal_price"]), df["modal_price"])
    df["max_price"] = np.fmax(df["max_price"].fillna(df["modal_price"]), df["modal_price"])

    # Exact duplicates (same row uploaded twice under spacing variants).
    before = len(df)
    df = df.drop_duplicates(subset=["date", "crop", "market", "variety", "grade",
                                    "modal_price"])
    report["dropped_duplicates"] = before - len(df)

    # One price per (date, crop, market): median across varieties/grades.
    daily = (df.groupby(["date", "crop", "market"], as_index=False)
               .agg(district=("district", "first"),
                    modal_price=("modal_price", "median"),
                    min_price=("min_price", "min"),
                    max_price=("max_price", "max"),
                    n_rows=("modal_price", "size")))

    # Outliers: compare with the trailing median of the previous 15 reports.
    daily = daily.sort_values(["crop", "market", "date"]).reset_index(drop=True)
    trailing = (daily.groupby(["crop", "market"])["modal_price"]
                     .transform(lambda s: s.shift(1).rolling(15, min_periods=5).median()))
    jump = (daily["modal_price"] / trailing - 1).abs()
    outlier = jump > 0.40
    report["dropped_outliers"] = int(outlier.sum())
    daily = daily[~outlier].copy()

    # Regional series: median across all markets that reported that day.
    region = (daily.groupby(["date", "crop"], as_index=False)
                   .agg(modal_price=("modal_price", "median"),
                        min_price=("min_price", "median"),
                        max_price=("max_price", "median"),
                        n_rows=("market", "nunique")))
    region["market"] = config.REGION_MARKET
    region["district"] = "All"
    daily = pd.concat([daily, region], ignore_index=True)

    report["clean_rows"] = len(daily)
    daily = daily[cols].sort_values(["crop", "market", "date"]).reset_index(drop=True)
    return daily, report


def daily_series(clean: pd.DataFrame, crop: str, market: str) -> pd.Series:
    """Calendar-daily price series; short gaps (Sundays, holidays) forward-filled."""
    s = (clean[(clean["crop"] == crop) & (clean["market"] == market)]
         .set_index("date")["modal_price"].sort_index())
    s.index = pd.DatetimeIndex(s.index)
    if s.empty:
        return s
    s = s[~s.index.duplicated(keep="last")]
    return s.asfreq("D").ffill(limit=config.FFILL_LIMIT_DAYS).dropna()


def eligible_series(clean: pd.DataFrame) -> list[tuple[str, str]]:
    """(crop, market) pairs with enough recent history to model."""
    if clean.empty:
        return []
    latest = clean["date"].max()
    g = clean.groupby(["crop", "market"])["date"].agg(["count", "max"]).reset_index()
    ok = (g["count"] >= config.MIN_HISTORY_DAYS) & \
         ((latest - g["max"]).dt.days <= config.STALE_AFTER_DAYS)
    return [(r.crop, r.market) for r in g[ok].itertuples()]
