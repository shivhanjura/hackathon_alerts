"""Devfolio: POST https://api.devfolio.co/api/search/hackathons (verified live)."""
from __future__ import annotations

from ..models import Hackathon, http_json, parse_dt

URL = "https://api.devfolio.co/api/search/hackathons"
PAGE = 24


def parse(hit: dict) -> Hackathon:
    it = hit.get("_source", hit)
    s = it.get("hackathon_setting") or {}
    sub = s.get("subdomain") or it.get("slug") or ""
    online = bool(it.get("is_online"))
    return Hackathon(
        source="devfolio",
        id=str(it.get("uuid") or it.get("slug")),
        title=(it.get("name") or "").strip(),
        url=f"https://{sub}.devfolio.co/" if sub else "https://devfolio.co/hackathons",
        mode="online" if online else "offline",
        city=it.get("city") or "",
        state=it.get("state") or "",
        country=it.get("country") or "",
        reg_start=parse_dt(s.get("reg_starts_at")),
        reg_end=parse_dt(s.get("reg_ends_at")),
        start=parse_dt(it.get("starts_at")),
        end=parse_dt(it.get("ends_at")),
        organizer=it.get("hosted_by") or "",
        official=bool(it.get("devfolio_official") or it.get("featured")),
        women_only=bool(s.get("women_only")),
        invite_only=bool(it.get("private")),
    )


def fetch(cfg: dict) -> list[Hackathon]:
    seen: dict[str, Hackathon] = {}
    for kind in ("application_open", "upcoming"):
        for page in range(10):
            j = http_json("POST", URL, json={"type": kind, "from": page * PAGE, "size": PAGE})
            hits = j.get("hits") or []
            if isinstance(hits, dict):  # elasticsearch-style {"hits": {"hits": [...]}}
                hits = hits.get("hits") or []
            for hit in hits:
                h = parse(hit)
                seen[h.key] = h
            if len(hits) < PAGE:
                break
    return list(seen.values())
