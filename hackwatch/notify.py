from __future__ import annotations

import os
import time

import requests


def send_telegram(messages: list[str], token: str | None = None, chat_id: str | None = None) -> None:
    token = token or os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = chat_id or os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        raise RuntimeError("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set")
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    for text in messages:
        for attempt in range(3):
            r = requests.post(url, json={
                "chat_id": chat_id, "text": text[:4096], "parse_mode": "HTML",
                "disable_web_page_preview": True}, timeout=20)
            if r.status_code == 429:  # rate limited: honour retry_after
                time.sleep(int(r.json().get("parameters", {}).get("retry_after", 3)) + 1)
                continue
            if not r.ok:
                # never include the URL (it contains the bot token) in the error
                raise RuntimeError(f"Telegram error {r.status_code}: {r.text[:200]}")
            break
        else:
            raise RuntimeError("Telegram rate-limited repeatedly")
        time.sleep(0.5)
