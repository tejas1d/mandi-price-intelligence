"""Telegram bot that answers messages (the daily alert itself is sent by the
pipeline: see mandi/alerts.py).

    python -m mandi.bot                       # run in this console (Ctrl+C stops)
    python -m mandi.bot --log data/logs/bot.log

Commands:
    /start   subscribe to the daily alert and get today's
    /today   today's prices and advice
    /stop    unsubscribe
    anything else -> a short help text

How it listens: "long polling". The bot asks Telegram for new messages and
Telegram holds the request open for up to 50 s until one arrives, so replies
are near-instant without a public web server (a webhook would need one). Only
one poller may run per bot token (Telegram answers 409 to a second one).
Messages sent while this laptop is off wait on Telegram's side (up to 24 h)
and are answered when the bot starts again.
"""

import argparse
import html
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path

import pandas as pd
import requests

from . import alerts, config, db
from .api import redact

API = "https://api.telegram.org/bot{token}/{method}"
POLL_SECONDS = 50
MAX_SUBSCRIBERS = 500          # a cap, so a spam wave can't make the daily job send forever

COMMANDS = [("today", "Today's prices and sell/wait advice"),
            ("start", "Get the daily alert every morning"),
            ("stop", "Stop the daily alert")]

HELP = ("🌾 I send daily mandi prices and sell/wait advice for cotton, soybean and tur "
        f"around {config.HOME_DISTRICT}.\n\n"
        "/today: today's prices and advice\n"
        "/start: get it every morning\n"
        "/stop: stop the daily message\n\n"
        f'More detail: <a href="{alerts.DASHBOARD_URL}">the dashboard</a>')


def current_alert() -> str:
    """Today's alert text, from the local database (or the published CSV)."""
    try:
        if config.DB_PATH.exists():
            with closing(sqlite3.connect(config.DB_PATH)) as c:
                sig = db.read_table(c, "signals")
        else:
            sig = pd.read_csv(config.DATA_DIR / "published" / "signals.csv")
        return alerts.build_message(sig)
    except Exception as e:          # never leave a user without an answer
        print(f"could not build alert: {e}")
        return "Sorry, today's prices aren't available right now. Please try again later."


def command(text: str) -> str:
    """'/Today@wardha_mandi_bot extra' -> '/today'; plain text -> ''."""
    word = (text or "").strip().split(maxsplit=1)[0] if (text or "").strip() else ""
    return word.split("@")[0].lower() if word.startswith("/") else ""


def handle(text: str, chat_id: str, name: str, subs: dict[str, str],
           alert_fn) -> tuple[list[str], dict[str, str]]:
    """Pure logic: (replies to send, new subscriber dict). No network, easy to test."""
    cmd = command(text)
    if cmd == "/start":
        if chat_id not in subs and len(subs) >= MAX_SUBSCRIBERS:
            return ["Sorry, the alert list is full right now. /today still works."], subs
        welcome = (f"🌾 Hi {html.escape(name or 'there', quote=False)}! You'll now get one "
                   f"short message each morning with mandi prices around "
                   f"{config.HOME_DISTRICT}, and whether to sell or wait. "
                   "Send /stop to unsubscribe.\n\nHere's today's:")
        return [welcome, alert_fn()], {**subs, chat_id: name or ""}
    if cmd in ("/today", "/price", "/prices"):
        return [alert_fn()], subs
    if cmd in ("/stop", "/unsubscribe"):
        if chat_id not in subs:
            return ["You weren't subscribed. Send /start to get the daily message."], subs
        return (["Done: no more daily messages. Send /start any time to come back."],
                {k: v for k, v in subs.items() if k != chat_id})
    return [HELP], subs


def call(token: str, method: str, params: dict, http_timeout: float = 30) -> dict:
    r = requests.post(API.format(token=token, method=method), json=params,
                      timeout=http_timeout)
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(f"{method}: HTTP {r.status_code} {data.get('description')}")
    return data


def run(token: str) -> None:
    try:
        call(token, "setMyCommands",
             {"commands": [{"command": c, "description": d} for c, d in COMMANDS]})
    except Exception as e:
        print(f"setMyCommands failed (menu only, carrying on): {redact(str(e), token)}")
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} bot listening", flush=True)

    offset, wait = None, 5
    while True:
        try:
            data = call(token, "getUpdates",
                        {"offset": offset, "timeout": POLL_SECONDS,
                         "allowed_updates": ["message"]},
                        http_timeout=POLL_SECONDS + 15)
            wait = 5
            for u in data["result"]:
                offset = u["update_id"] + 1          # confirms it: never answered twice
                m = u.get("message") or {}
                if "text" not in m:
                    continue
                chat = m["chat"]
                chat_id = str(chat["id"])
                name = chat.get("first_name") or chat.get("title") or ""
                subs = alerts.load_subscribers()
                replies, new_subs = handle(m["text"], chat_id, name, subs, current_alert)
                if new_subs != subs:
                    alerts.save_subscribers(new_subs)
                for reply in replies:
                    alerts.post(token, chat_id, reply)
                print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} chat {chat_id}: "
                      f"{command(m['text']) or 'text'} -> {len(replies)} repl"
                      f"{'y' if len(replies) == 1 else 'ies'}; "
                      f"{len(new_subs)} subscribers", flush=True)
        except KeyboardInterrupt:
            raise
        except Exception as e:   # network down, Telegram hiccup, 409 from a second poller...
            print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} poll failed, retry in {wait}s: "
                  f"{redact(str(e), token)}", flush=True)
            time.sleep(wait)
            wait = min(wait * 2, 300)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="mandi.bot")
    p.add_argument("--log", type=Path, help="append output to this file")
    args = p.parse_args(argv)
    if args.log:
        args.log.parent.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(args.log, "a", encoding="utf-8", buffering=1)
    token = alerts.token()
    if not token:
        print("TELEGRAM_BOT_TOKEN missing in .env; bot not started.")
        return 1
    try:
        run(token)
    except KeyboardInterrupt:
        print("bot stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
