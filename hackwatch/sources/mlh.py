"""MLH season page scraper. UNTESTED against the live page (selectors written from
memory of MLH's markup); disabled by default in config.yaml. If it breaks, the
health check alerts you after 3 failed runs."""
from __future__ import annotations

from datetime import datetime

import requests

from ..models import UA, Hackathon, parse_dt


def fetch(cfg: dict) -> list[Hackathon]:
    from bs4 import BeautifulSoup  # lazy: only needed when enabled

    now = datetime.now()
    season = now.year + 1 if now.month >= 8 else now.year
    url = f"https://mlh.io/seasons/{season}/events"
    r = requests.get(url, headers={"User-Agent": UA}, timeout=25)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    out: list[Hackathon] = []
    for card in soup.select("div.event-wrapper"):
        link = card.select_one("a.event-link")
        name = card.select_one(".event-name")
        if not link or not name:
            continue

        def meta(prop):
            el = card.select_one(f'[itemprop="{prop}"]')
            return (el.get("content") or el.get_text(strip=True)) if el else ""

        notes = card.get_text(" ", strip=True).lower()
        digital = "digital" in notes
        out.append(Hackathon(
            source="mlh",
            id=link["href"].rstrip("/").split("/")[-1].split("?")[0],
            title=name.get_text(strip=True),
            url=link["href"],
            mode="online" if digital else "offline",
            city="" if digital else meta("city"),
            state="" if digital else meta("state"),
            start=parse_dt(meta("startDate")),
            end=parse_dt(meta("endDate")),
            official=True,  # MLH-listed events count as "major" for the offline rule
        ))
    return out
