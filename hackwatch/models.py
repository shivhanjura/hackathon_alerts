from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timezone

import requests

UA = "Mozilla/5.0 (compatible; hackwatch/1.0; personal hackathon notifier)"


@dataclass
class Hackathon:
    source: str
    id: str
    title: str
    url: str
    mode: str = "online"  # online | offline | hybrid
    city: str = ""
    state: str = ""
    country: str = ""
    reg_start: datetime | None = None
    reg_end: datetime | None = None  # registration (or submission) deadline
    start: datetime | None = None
    end: datetime | None = None
    prize_usd: float | None = None
    prize_text: str = ""
    organizer: str = ""
    official: bool = False  # flagged featured/official by the platform
    women_only: bool = False
    invite_only: bool = False

    @property
    def key(self) -> str:
        return f"{self.source}:{self.id}"


def parse_dt(value) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def reg_state(h: Hackathon, now: datetime) -> str:
    """closed | upcoming | open"""
    if h.reg_end and h.reg_end < now:
        return "closed"
    if h.reg_start and h.reg_start > now:
        return "upcoming"
    return "open"


def http_json(method: str, url: str, *, retries: int = 3, **kwargs):
    headers = {"User-Agent": UA, "Accept": "application/json", **kwargs.pop("headers", {})}
    last: Exception | None = None
    for attempt in range(retries):
        try:
            r = requests.request(method, url, headers=headers, timeout=25, **kwargs)
            r.raise_for_status()
            return r.json()
        except Exception as e:  # noqa: BLE001 - retry on anything network/JSON related
            last = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"{method} {url} failed: {last}")
