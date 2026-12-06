"""Telegram alert: a short daily SELL/HOLD message for the home district.

Setup (once): talk to @BotFather on Telegram -> /newbot -> copy the token.
Send your bot any message, then open
https://api.telegram.org/bot<TOKEN>/getUpdates to find your chat id.
Put TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env.

Recipients: the owner (TELEGRAM_CHAT_ID) plus everyone who sent the bot /start
(data/subscribers.json, kept by mandi/bot.py; git-ignored: chat ids are
personal data).
"""

import html
import json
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


SUBSCRIBERS_PATH = config.DATA_DIR / "subscribers.json"


def token() -> str:
    load_dotenv(config.ROOT / ".env")
    return os.getenv("TELEGRAM_BOT_TOKEN", "").strip()


def load_subscribers(path=None) -> dict[str, str]:
    """{chat_id: first name} of everyone subscribed via /start."""
    path = path or SUBSCRIBERS_PATH
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def save_subscribers(subs: dict[str, str], path=None) -> None:
    path = path or SUBSCRIBERS_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(subs, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)          # atomic: the daily job never reads a half-written file


def recipients(owner: str, subs: dict[str, str]) -> list[str]:
    """Owner first, then subscribers; each chat once."""
    out = [owner] if owner else []
    return out + [c for c in subs if c not in out]


def post(tok: str, chat_id: str, text: str) -> bool:
    """One message to one chat. Never raises; errors are printed with the token hidden."""
    try:
        r = requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                          json={"chat_id": chat_id, "text": text, "parse_mode": "HTML",
                                "disable_web_page_preview": True}, timeout=30)
        if r.status_code != 200:
            print(f"Telegram error HTTP {r.status_code} for chat {chat_id}: "
                  f"{redact(r.text[:300], tok)}")
            return False
        return True
    except requests.RequestException as e:
        print(f"Telegram request failed: {redact(str(e), tok)}")
        return False


def send(text: str) -> bool:
    """Send the daily alert to the owner and every subscriber."""
    tok = token()
    owner = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    to = recipients(owner, load_subscribers())
    if not tok or not to:
        print("Telegram not configured (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID); "
              "message below was not sent:\n")
        print(text)
        return False
    ok = sum(post(tok, c, text) for c in to)
    print(f"Telegram alert sent to {ok} of {len(to)} chats.")
    return ok > 0
