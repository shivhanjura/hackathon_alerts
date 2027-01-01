from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

from . import engine, notify
from .sources import devfolio, devpost, mlh, unstop

SOURCES = {"devfolio": devfolio.fetch, "unstop": unstop.fetch, "devpost": devpost.fetch, "mlh": mlh.fetch}
ROOT = Path(__file__).resolve().parent.parent


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="hackwatch")
    ap.add_argument("--config", default=str(ROOT / "config.yaml"))
    ap.add_argument("--state", default=str(ROOT / "state" / "seen.json"))
    ap.add_argument("--dry-run", action="store_true", help="print messages, don't send or save state")
    ap.add_argument("--digest", action="store_true", help="force the open-registration digest now")
    ap.add_argument("--test-telegram", action="store_true", help="send a hello message and exit")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if args.test_telegram:
        notify.send_telegram(["✅ hackwatch is connected."])
        return 0

    cfg = yaml.safe_load(Path(args.config).read_text())
    state_path = Path(args.state)
    old_text = state_path.read_text() if state_path.exists() else ""
    state = json.loads(old_text or "{}")
    now = datetime.now(timezone.utc)

    fetchers = {n: f for n, f in SOURCES.items() if cfg.get("sources", {}).get(n, {}).get("enabled")}
    items, health_alerts = engine.collect(cfg, state, fetchers)
    # source-health warnings ride along in the next daily digest instead of pinging separately
    if health_alerts:
        state.setdefault("pending_notes", []).extend(health_alerts)
    msgs, new_state = engine.process(items, state, cfg, now, force_digest=args.digest)
    logging.info("fetched %d items, %d messages to send", len(items), len(msgs))

    if args.dry_run:
        for m in msgs:
            print(m, "\n" + "-" * 40)
        return 0

    if msgs:
        notify.send_telegram(msgs)  # raises on failure -> state not saved -> retried next run
    new_text = json.dumps(new_state, indent=1, sort_keys=True) + "\n"
    if new_text != old_text:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(new_text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
