"""SYNTHETIC demo data, shaped exactly like API records, including the mess.

Used for tests and to try the dashboard when data.gov.in is down.
These are NOT real prices; the dashboard shows a banner whenever demo data is used.
"""

import numpy as np
import pandas as pd

MARKETS = [  # (district, market) - plausible names, synthetic prices
    ("Wardha", "Wardha"), ("Wardha", "Hinganghat"), ("Wardha", "Arvi"),
    ("Nagpur", "Nagpur"), ("Amravati", "Amravati"), ("Yavatmal", "Yavatmal"),
]
CROPS = {  # commodity names as the source spells them, base price Rs/q, harvest month
    "Cotton": (7200, 11),
    "Soyabean": (4600, 10),
    "Arhar (Tur/Red Gram)(Whole)": (7600, 1),
}


def make_records(start="2024-06-01", end="2026-12-03", seed=7) -> list[dict]:
    rng = np.random.default_rng(seed)
    days = pd.date_range(start, end, freq="D")
    days = days[days.dayofweek != 6]                     # no trading on Sundays
    recs = []
    for commodity, (base, harvest) in CROPS.items():
        # Shared regional price: random walk + seasonal dip after harvest.
        walk = np.cumsum(rng.normal(0, 0.006, len(days)))
        season = -0.06 * np.cos(2 * np.pi * (days.month - harvest - 3) / 12)
        regional = base * np.exp(walk + season)
        for district, market in MARKETS:
            premium = rng.normal(0, 0.02)
            noise = rng.normal(0, 0.012, len(days))
            report = rng.random(len(days)) > 0.12      # markets skip ~12 % of days
            for d, p, n, ok in zip(days, regional, noise, report):
                if not ok:
                    continue
                modal = round(p * np.exp(premium + n), -1)
                name = commodity
                if commodity.startswith("Arhar") and rng.random() < 0.3:
                    name = "Arhar(Tur/Red Gram)(Whole)"   # the real spelling split
                rec = {"State": "Maharashtra", "District": district,
                       "Market": f" {market} " if rng.random() < 0.05 else market,
                       "Commodity": name, "Variety": "Other", "Grade": "FAQ",
                       "Arrival_Date": d.strftime("%d/%m/%Y"),
                       "Min_Price": str(modal - 300), "Max_Price": str(modal + 250),
                       "Modal_Price": str(modal)}
                r = rng.random()
                if r < 0.003:
                    rec["Modal_Price"] = str(round(modal / 100, 2))   # typed per kg
                elif r < 0.006:
                    rec["Modal_Price"] = str(modal * 10)              # extra zero
                elif r < 0.009:
                    rec["Min_Price"], rec["Max_Price"] = rec["Max_Price"], rec["Min_Price"]
                recs.append(rec)
    return recs
