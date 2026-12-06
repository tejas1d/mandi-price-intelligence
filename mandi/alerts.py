"""Telegram alert: a short daily SELL/HOLD message for the home district.

Setup (once): talk to @BotFather on Telegram -> /newbot -> copy the token.
Send your bot any message, then open
https://api.telegram.org/bot<TOKEN>/getUpdates to find your chat id.
Put TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env (and in GitHub secrets).
"""

import html
import os

import pandas as pd
import requests
from dotenv import load_dotenv

from . import config
from .api import redact

DASHBOARD_URL = "https://vidarbha-mandi-prices.streamlit.app"
CROP_NAME = {"cotton": "Cotton", "soybean": "Soybean", "tur": "Tur"}
FRESH_DAYS = 7    # a market's price counts as "today's" if reported within a week


def _rs(x: float) -> str:
    return f"₹{x:,.0f}"


def build_message(signals: pd.DataFrame) -> str:
    """Short enough to read on a phone lock screen: one line per crop for the
    home district, then detail only where waiting is advised (HOLD)."""
    if signals.empty:
        return "🌾 Mandi Price Intelligence: no forecasts today (not enough data)."
    sig = signals.assign(as_of=pd.to_datetime(signals["as_of"]))
    latest = sig["as_of"].max()
    home = sig[sig["district"] == config.HOME_DISTRICT]
    fresh = home[home["as_of"] >= latest - pd.Timedelta(days=FRESH_DAYS)]

    lines = [f"🌾 <b>Mandi prices · {config.HOME_DISTRICT} area</b> "
             f"({latest.strftime('%d %b %Y')})", ""]
    for crop in [c for c in CROP_NAME if c in set(sig["crop"])]:
        f = fresh[fresh["crop"] == crop]
        h = home[home["crop"] == crop]
        name = f"<b>{CROP_NAME[crop]}</b>"
        if f.empty:
            lines.append(f"{name}: no {config.HOME_DISTRICT} market reported this week")
            continue
        here = f[f["market"] == config.HOME_DISTRICT]
        price = (f"{_rs(here['last_price'].iloc[0])} at {config.HOME_DISTRICT}" if len(here)
                 else f"{_rs(f['last_price'].median())} typical")
        best = f.loc[f["last_price"].idxmax()]
        best_txt = (f" · best {html.escape(best['market'], quote=False)} {_rs(best['last_price'])}"
                    if best["market"] != config.HOME_DISTRICT else "")
        n_hold = int((h["signal"] == "HOLD").sum())
        verdict = (f"🟡 wait at {n_hold} of {len(h)} markets" if n_hold
                   else "🟢 sell now")
        lines.append(f"{name}: {price}{best_txt} · {verdict}")

    holds = home[home["signal"] == "HOLD"].sort_values("expected_change", ascending=False)
    if len(holds):
        lines += ["", "🟡 <b>Worth waiting 2 weeks</b>"]
        for r in holds.itertuples():
            lines.append(f"• {CROP_NAME.get(r.crop, r.crop)} · "
                         f"{html.escape(r.market, quote=False)}: {_rs(r.last_price)} → "
                         f"{_rs(r.forecast_price)} ({r.expected_change:+.1%}); forecasts "
                         f"here beat 'no change' by {r.skill:.0%}")
    lines += ["", f'<a href="{DASHBOARD_URL}">Full details and other markets</a>',
              "<i>Forecasts can be wrong. Not financial advice.</i>"]
    return "\n".join(lines)


def send(text: str) -> bool:
    load_dotenv(config.ROOT / ".env")
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("Telegram not configured (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID); "
              "message below was not sent:\n")
        print(text)
        return False
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
                          timeout=30)
        if r.status_code != 200:
            print(f"Telegram error HTTP {r.status_code}: {redact(r.text[:300], token)}")
            return False
    except requests.RequestException as e:
        print(f"Telegram request failed: {redact(str(e), token)}")
        return False
    print("Telegram alert sent.")
    return True
