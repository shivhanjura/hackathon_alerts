"""Offline tests. Fixtures are trimmed copies of real responses observed on 2026-12-07."""
from datetime import datetime, timedelta, timezone

import yaml

from hackwatch import engine
from hackwatch.filters import wanted
from hackwatch.models import Hackathon
from hackwatch.sources import devfolio, devpost, unstop

NOW = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)  # 15:30 IST
CFG = yaml.safe_load(open("config.yaml"))

DEVPOST = {"id": 31572, "title": "Codegeist 2026", "displayed_location": {"icon": "globe", "location": "Online"},
           "url": "https://codegeist2026.devpost.com/", "submission_period_dates": "Oct 27 - Dec 22, 2026",
           "prize_amount": "$<span data-currency-value>120,000</span>", "organization_name": "Atlassian",
           "featured": False, "invite_only": False}
UNSTOP = {"id": 1846518, "title": "PROJECT ZERO 2027", "region": "online",
          "seo_url": "https://unstop.com/hackathons/project-zero-2027-1846518",
          "organisation": {"name": "Code-A-Nova"}, "address_with_country_logo": [],
          "regnRequirements": {"start_regn_dt": "2026-12-06T00:00:00+05:30", "end_regn_dt": "2027-01-10T00:00:00+05:30"}}
DEVFOLIO = {"uuid": "65d42f71", "name": "promptwaves", "is_online": True, "city": None, "state": None, "country": None,
            "starts_at": "2026-12-09T12:30:00+00:00", "ends_at": "2026-12-10T14:30:00+00:00",
            "hackathon_setting": {"reg_starts_at": "2026-11-21T18:30:00+00:00",
                                  "reg_ends_at": "2026-12-08T18:29:00+00:00", "subdomain": "promptwaves",
                                  "women_only": False},
            "prizes": [{"name": "promptwaves", "desc": "Cash Prize"}], "private": False}


def H(**kw):
    base = dict(source="devfolio", id="x", title="T", url="https://e.co", mode="online",
                reg_start=NOW - timedelta(days=1), reg_end=NOW + timedelta(days=10))
    base.update(kw)
    return Hackathon(**base)


def test_parsers_on_real_shapes():
    d = devpost.parse(DEVPOST, "open")
    assert d.mode == "online" and d.prize_usd == 120000 and d.reg_end.day == 22 and d.start.month == 10
    u = unstop.parse(UNSTOP)
    assert u.mode == "online" and u.reg_end.year == 2027 and u.url.startswith("https://unstop.com/")
    f = devfolio.parse(DEVFOLIO)
    assert f.url == "https://promptwaves.devfolio.co/" and f.mode == "online" and f.reg_end.day == 8
    assert devfolio.parse({"_source": DEVFOLIO}).id == "65d42f71"


def test_devpost_date_ranges():
    assert devpost.parse_range("Dec 20, 2026 - Jan 5, 2027")[0].year == 2026
    s, e = devpost.parse_range("Dec 5 - 10, 2026")
    assert (s.day, e.day, e.month) == (5, 10, 12)
    assert devpost.parse_range("garbage") == (None, None)


def test_location_rules():
    assert wanted(H(), CFG, NOW)
    assert not wanted(H(mode="offline", city="Mumbai"), CFG, NOW)
    assert wanted(H(mode="offline", city="Bengaluru"), CFG, NOW)
    assert wanted(H(mode="offline", city="Chennai"), CFG, NOW)
    assert wanted(H(mode="offline", city="Mumbai", title="Smart India Hackathon 2026"), CFG, NOW)
    assert wanted(H(mode="offline", city="Pune", prize_usd=50000), CFG, NOW)
    assert wanted(H(mode="offline", city="Pune", official=True), CFG, NOW)
    assert not wanted(H(mode="hybrid", city="Mumbai"), CFG, NOW)


def test_status_and_exclusions():
    assert not wanted(H(reg_end=NOW - timedelta(hours=1)), CFG, NOW)
    assert wanted(H(reg_start=NOW + timedelta(days=10), reg_end=NOW + timedelta(days=30)), CFG, NOW)
    assert not wanted(H(reg_start=NOW + timedelta(days=90), reg_end=NOW + timedelta(days=120)), CFG, NOW)
    assert not wanted(H(women_only=True), CFG, NOW)
    assert not wanted(H(invite_only=True), CFG, NOW)


def test_first_run_digest_then_only_new_alerts():
    a, b = H(id="a", title="Alpha"), H(id="b", title="Beta")
    msgs, st = engine.process([a, b], {}, CFG, NOW)
    assert len(msgs) == 1 and "Alpha" in msgs[0] and "Beta" in msgs[0]  # digest only, no per-item flood
    # same data, later same day: nothing
    msgs, st = engine.process([a, b], st, CFG, NOW + timedelta(minutes=30))
    assert msgs == []
    # new hackathon appears -> one alert
    c = H(id="c", title="Gamma")
    msgs, st = engine.process([a, b, c], st, CFG, NOW + timedelta(hours=1))
    assert len(msgs) == 1 and "🆕" in msgs[0] and "Gamma" in msgs[0]
    msgs, st = engine.process([a, b, c], st, CFG, NOW + timedelta(hours=2))
    assert msgs == []


def _alerts(msgs):
    return [m for m in msgs if "open now (" not in m and "Opening soon (" not in m]


def test_registration_opens_later_and_closing_soon():
    up = H(id="u", title="Later", reg_start=NOW + timedelta(days=3), reg_end=NOW + timedelta(days=20))
    _, st = engine.process([], {}, CFG, NOW)  # initialise
    msgs, st = engine.process([up], st, CFG, NOW)
    assert len(msgs) == 1 and "🔜" in msgs[0]
    later = NOW + timedelta(days=3, hours=1)
    msgs, st = engine.process([up], st, CFG, later)
    msgs = _alerts(msgs)
    assert len(msgs) == 1 and "just opened" in msgs[0]
    near_end = up.reg_end - timedelta(hours=10)
    msgs, st = engine.process([up], st, CFG, near_end)
    msgs = _alerts(msgs)
    assert len(msgs) == 1 and "Closing soon" in msgs[0]
    msgs, st = engine.process([up], st, CFG, near_end + timedelta(minutes=30))
    assert _alerts(msgs) == []


def test_daily_digest_once_per_day_after_9_ist():
    a = H(id="a")
    _, st = engine.process([a], {}, CFG, NOW)
    next_day_early = datetime(2026, 12, 8, 2, 0, tzinfo=timezone.utc)  # 07:30 IST
    msgs, st = engine.process([a], st, CFG, next_day_early)
    assert msgs == []
    next_day = datetime(2026, 12, 8, 4, 0, tzinfo=timezone.utc)  # 09:30 IST
    msgs, st = engine.process([a], st, CFG, next_day)
    assert len(msgs) == 1
    msgs, st = engine.process([a], st, CFG, next_day + timedelta(hours=1))
    assert msgs == []


def test_source_failure_alert_and_recovery():
    def boom(cfg):
        raise RuntimeError("403")
    state = {}
    for i in range(2):
        _, alerts = engine.collect(CFG, state, {"unstop": boom})
        assert alerts == []
    _, alerts = engine.collect(CFG, state, {"unstop": boom})
    assert len(alerts) == 1 and "failed 3 runs" in alerts[0]
    _, alerts = engine.collect(CFG, state, {"unstop": boom})
    assert alerts == []  # alert only once
    _, alerts = engine.collect(CFG, state, {"unstop": lambda cfg: [H()]})
    assert "working again" in alerts[0]
    # zero results counts as failure
    _, _ = engine.collect(CFG, state, {"unstop": lambda cfg: []})
    assert state["health"]["unstop"]["fails"] == 1


def test_failed_source_does_not_trigger_false_new_alerts():
    a = H(id="a")
    _, st = engine.process([a], {}, CFG, NOW)
    msgs, st = engine.process([], st, CFG, NOW + timedelta(minutes=30))  # source down -> no items
    msgs, st = engine.process([a], st, CFG, NOW + timedelta(hours=1))   # back -> not "new"
    assert msgs == []
