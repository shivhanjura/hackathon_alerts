"""Unstop: GET /api/public/opportunity/search-result (verified live)."""
from __future__ import annotations

from ..models import Hackathon, http_json, parse_dt

URL = "https://unstop.com/api/public/opportunity/search-result"


def _address(it: dict) -> dict:
    a = it.get("address_with_country_logo")
    if isinstance(a, list):
        a = a[0] if a else {}
    return a if isinstance(a, dict) else {}


def _prize_total(it: dict) -> float:
    # Prize shape not verified; best effort, silently 0 when unknown.
    total = 0.0
    for p in it.get("prizes") or []:
        try:
            total += float(p.get("cash") or 0) if isinstance(p, dict) else 0
        except (TypeError, ValueError):
            pass
    return total


def parse(it: dict, fx_inr_per_usd: float = 85.0) -> Hackathon:
    reg = it.get("regnRequirements") or {}
    addr = _address(it)
    country = (addr.get("country") or {}).get("name", "") if isinstance(addr.get("country"), dict) else ""
    total = _prize_total(it)
    url = it.get("seo_url") or f"https://unstop.com/{it.get('public_url', '')}"
    return Hackathon(
        source="unstop",
        id=str(it["id"]),
        title=(it.get("title") or "").strip(),
        url=url,
        mode=(it.get("region") or "online").lower(),
        city=addr.get("city") or "",
        state=addr.get("state") or "",
        country=country,
        reg_start=parse_dt(reg.get("start_regn_dt")),
        reg_end=parse_dt(reg.get("end_regn_dt")) or parse_dt(it.get("end_date")),
        prize_usd=(total / fx_inr_per_usd) if total else None,
        prize_text=f"₹{total:,.0f}" if total else "",
        organizer=((it.get("organisation") or {}).get("name") or ""),
    )


def fetch(cfg: dict) -> list[Hackathon]:
    fx = float(cfg.get("fx_inr_per_usd", 85))
    out: list[Hackathon] = []
    for page in range(1, 15):
        j = http_json("GET", URL, params={
            "opportunity": "hackathons", "page": page, "per_page": 40, "oppstatus": "open"})
        d = j.get("data") or {}
        out += [parse(it, fx) for it in d.get("data") or []]
        if page >= (d.get("last_page") or 1):
            break
    return out
