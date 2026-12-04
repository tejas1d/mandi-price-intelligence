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

EMOJI = {"HOLD": "🟡 HOLD", "SELL": "🟢 SELL NOW"}


def build_message(signals: pd.DataFrame) -> str:
    if signals.empty:
        return "🌾 Mandi Price Intelligence: no forecasts today (not enough data)."
    rows = signals[(signals["district"] == config.HOME_DISTRICT) |
                   (signals["market"] == config.REGION_MARKET)]
    rows = rows.sort_values(["crop", "market"])
    as_of = pd.to_datetime(signals["as_of"]).max().strftime("%d %b %Y")
    lines = [f"🌾 <b>Mandi prices, {config.HOME_DISTRICT} area</b> (data up to {as_of})", ""]
    for r in rows.itertuples():
        lines.append(f"<b>{r.crop.title()} · {html.escape(r.market, quote=False)}</b>: "
                     f"₹{r.last_price:,.0f}/q → {r.horizon}d forecast "
                     f"₹{r.forecast_price:,.0f} ({r.expected_change:+.1%})")
        lines.append(f"{EMOJI.get(r.signal, r.signal)}: {html.escape(r.reason, quote=False)}")
        lines.append("")
    lines.append("<i>Forecasts can be wrong. Not financial advice.</i>")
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
