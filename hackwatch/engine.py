from __future__ import annotations

import copy
import html
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .filters import wanted
from .models import Hackathon, reg_state

log = logging.getLogger("hackwatch")
LABEL = {"devfolio": "Devfolio", "unstop": "Unstop", "devpost": "Devpost", "mlh": "MLH"}
PRUNE_DAYS = 120
CLOSING_HOURS = 48


# ---------- collection with per-source health tracking ----------
def collect(cfg: dict, state: dict, fetchers: dict) -> tuple[list[Hackathon], list[str]]:
    items: list[Hackathon] = []
    alerts: list[str] = []
    health = state.setdefault("health", {})
    for name, fn in fetchers.items():
        h = health.setdefault(name, {"fails": 0, "alerted": False})
        try:
            got = fn(cfg)
            if not got:
                raise RuntimeError("returned 0 hackathons (layout/API change?)")
            items += got
            if h["alerted"]:
                alerts.append(f"✅ <b>{LABEL.get(name, name)}</b> source is working again.")
            h.update(fails=0, alerted=False)
        except Exception as e:  # noqa: BLE001
            h["fails"] += 1
            log.warning("source %s failed (%d in a row): %s", name, h["fails"], e)
            if h["fails"] >= 3 and not h["alerted"]:
                alerts.append(
                    f"⚠️ <b>{LABEL.get(name, name)}</b> has failed {h['fails']} runs in a row: "
                    f"{html.escape(str(e))[:200]}")
                h["alerted"] = True
    return items, alerts


# ---------- formatting ----------
def _left(delta: timedelta) -> str:
    mins = int(delta.total_seconds() // 60)
    if mins < 60:
        return f"{max(mins, 0)}m"
    if mins < 48 * 60:
        return f"{mins // 60}h"
    return f"{mins // 1440}d"


def card(h: Hackathon, now: datetime, tz: ZoneInfo, headline: str = "") -> str:
    st = reg_state(h, now)
    mode = {"online": "Online", "offline": "In-person", "hybrid": "Hybrid"}.get(h.mode, h.mode)
    if h.mode != "online" and (h.city or h.state):
        mode += f" – {html.escape(h.city or h.state)}"
    if st == "open":
        reg = "Registration <b>open</b>"
        if h.reg_end:
            reg += f" · closes {h.reg_end.astimezone(tz):%d %b} (in {_left(h.reg_end - now)})"
    else:
        reg = "Registration opens "
        reg += f"{h.reg_start.astimezone(tz):%d %b}" if h.reg_start else "soon"
    lines = [f"{headline} <b>{html.escape(h.title)}</b>".strip(),
             f"{LABEL.get(h.source, h.source)} · {mode}", reg]
    if h.prize_text:
        lines.append(f"Prize: {html.escape(h.prize_text)}")
    lines.append(html.escape(h.url))
    return "\n".join(lines)


def _chunk(blocks: list[str], limit: int = 3800) -> list[str]:
    out, cur = [], ""
    for b in blocks:
        if cur and len(cur) + len(b) + 2 > limit:
            out.append(cur)
            cur = ""
        cur = f"{cur}\n\n{b}" if cur else b
    if cur:
        out.append(cur)
    return out


def digest(wanted_items: list[Hackathon], now: datetime, tz: ZoneInfo,
           notes: list[str] | None = None) -> list[str]:
    far = datetime.max.replace(tzinfo=now.tzinfo)
    open_ = sorted((h for h in wanted_items if reg_state(h, now) == "open"),
                   key=lambda h: h.reg_end or far)
    blocks: list[str] = list(notes or [])
    if open_:
        blocks.append(f"📋 <b>Registration open now ({len(open_)})</b>")
        for h in open_:
            urgent = h.reg_end and h.reg_end - now <= timedelta(hours=CLOSING_HOURS)
            blocks.append(card(h, now, tz, "⏰" if urgent else "•"))
    else:
        blocks.append("📋 No matching hackathons with open registration today.")
    return _chunk(blocks)


# ---------- diffing ----------
def process(items: list[Hackathon], state: dict, cfg: dict, now: datetime,
            force_digest: bool = False) -> tuple[list[str], dict]:
    """Only two kinds of messages: the daily digest (registration-open hackathons only,
    plus any pending source-health notes) and a one-off 'closes within 48h' alert."""
    tz = ZoneInfo(cfg.get("timezone", "Asia/Kolkata"))
    st = copy.deepcopy(state)
    st.setdefault("items", {})
    today = now.astimezone(tz).date().isoformat()

    unique = {h.key: h for h in items}
    good = [h for h in unique.values() if wanted(h, cfg, now) and reg_state(h, now) == "open"]
    msgs: list[str] = []

    for h in good:
        rec = st["items"].setdefault(h.key, {"title": h.title, "first_seen": today, "closing": False})
        closing = bool(h.reg_end and timedelta(0) < h.reg_end - now <= timedelta(hours=CLOSING_HOURS))
        if closing and not rec.get("closing"):
            rec["closing"] = True
            msgs.append(card(h, now, tz, "⏰ Registration closes soon:"))
        rec["last_seen"] = today

    due = now.astimezone(tz).hour >= cfg.get("digest_hour", 9) and st.get("last_digest") != today
    if force_digest or due:
        notes = st.pop("pending_notes", [])
        msgs += digest(good, now, tz, notes)
        st["last_digest"] = today

    cutoff = (now - timedelta(days=PRUNE_DAYS)).astimezone(tz).date().isoformat()
    st["items"] = {k: v for k, v in st["items"].items() if v.get("last_seen", today) >= cutoff}
    st["initialized"] = True
    return msgs, st
