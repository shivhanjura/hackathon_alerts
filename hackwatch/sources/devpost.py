"""Devpost: public JSON endpoint https://devpost.com/api/hackathons (verified live)."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from ..models import Hackathon, http_json

URL = "https://devpost.com/api/hackathons"
_M = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_RANGE = re.compile(
    r"\s*([A-Za-z]{3})[a-z]* (\d{1,2})(?:, (\d{4}))? - (?:([A-Za-z]{3})[a-z]* )?(\d{1,2}), (\d{4})")


def parse_range(s: str):
    m = _RANGE.match(s or "")
    if not m:
        return None, None
    m1, d1, y1, m2, d2, y2 = m.groups()
    m1, m2 = m1.lower(), (m2 or m1).lower()
    if m1 not in _M or m2 not in _M:
        return None, None
    y2 = int(y2)
    y1 = int(y1) if y1 else (y2 if _M[m1] <= _M[m2] else y2 - 1)
    ist = timezone(timedelta(hours=5, minutes=30))
    start = datetime(y1, _M[m1], int(d1), tzinfo=ist)
    end = datetime(y2, _M[m2], int(d2), 23, 59, tzinfo=ist)
    return start, end


def parse(it: dict, status: str) -> Hackathon:
    loc = (it.get("displayed_location") or {}).get("location") or ""
    online = loc.strip().lower() in ("online", "")
    start, end = parse_range(it.get("submission_period_dates") or "")
    prize_text = re.sub(r"<[^>]+>", "", it.get("prize_amount") or "").strip()
    prize_usd = None
    if prize_text.startswith("$"):
        digits = re.sub(r"[^\d.]", "", prize_text)
        prize_usd = float(digits) if digits else None
    return Hackathon(
        source="devpost",
        id=str(it["id"]),
        title=it.get("title", "").strip(),
        url=it.get("url", ""),
        mode="online" if online else "offline",
        city="" if online else loc,
        reg_start=start if status == "upcoming" else None,
        reg_end=end,  # submission deadline; Devpost doesn't expose a separate reg deadline
        start=start,
        end=end,
        prize_usd=prize_usd,
        prize_text=prize_text if prize_text not in ("", "$0") else "",
        organizer=it.get("organization_name") or "",
        official=bool(it.get("featured")),
        invite_only=bool(it.get("invite_only")),
    )


def fetch(cfg: dict) -> list[Hackathon]:
    out: list[Hackathon] = []
    for status in ("open", "upcoming"):
        for page in range(1, 16):
            j = http_json("GET", URL, params={"status[]": status, "page": page})
            items = j.get("hackathons") or []
            if not items:
                break
            out += [parse(it, status) for it in items]
            meta = j.get("meta") or {}
            if page * (meta.get("per_page") or 9) >= (meta.get("total_count") or 0):
                break
    return out
