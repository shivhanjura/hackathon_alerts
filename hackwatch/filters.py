from __future__ import annotations

import re
from datetime import datetime, timedelta

from .models import Hackathon, reg_state


def is_major(h: Hackathon, cfg: dict) -> bool:
    maj = cfg.get("major", {})
    if h.official:
        return True
    minimum = maj.get("prize_usd_min")
    if minimum and h.prize_usd and h.prize_usd >= minimum:
        return True
    text = f"{h.title} {h.organizer}"
    for kw in maj.get("keywords", []):
        if re.search(rf"\b{re.escape(kw)}\b", text, re.I):
            return True
    return False


def location_ok(h: Hackathon, cfg: dict) -> bool:
    loc = cfg.get("location", {})
    if h.mode == "online":
        return True
    if h.mode == "hybrid" and loc.get("hybrid_counts_as_online"):
        return True
    place = f"{h.city} {h.state}".lower()
    if any(c.lower() in place for c in loc.get("home_cities", [])):
        return True
    return is_major(h, cfg)


def wanted(h: Hackathon, cfg: dict, now: datetime) -> bool:
    st = reg_state(h, now)
    if st == "closed":
        return False
    if h.end and h.end < now:
        return False
    if st == "upcoming":
        horizon = timedelta(days=cfg.get("horizon_days", 45))
        if h.reg_start and h.reg_start - now > horizon:
            return False
    ex = cfg.get("exclude", {})
    if ex.get("women_only") and h.women_only:
        return False
    if ex.get("invite_only") and h.invite_only:
        return False
    if ex.get("title_regex") and re.search(ex["title_regex"], h.title):
        return False
    return location_ok(h, cfg)
