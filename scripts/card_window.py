#!/usr/bin/env python3
"""Is a UFC card on right now? Automatic data publishing waits until it is over.

A deploy restarts the server, and a server with a disk is briefly offline while it restarts. During a card
that would cut live results, so the scheduled data workflows skip their run inside this window:
from one hour before the first bout until four hours after the main card starts (about the end of the card).

Usage: python3 scripts/card_window.py [--events FILE] [--github-output]
Prints the decision; with --github-output also writes live=true|false to $GITHUB_OUTPUT.
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BEFORE = timedelta(hours=1)
AFTER = timedelta(hours=4)


def _time(value):
    if not value:
        return None
    try:
        moment = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def live_card(events, now):
    """The card whose window contains now, or None."""
    for event in events:
        if event.get('status') == 'completed':
            continue
        starts = ((event.get('sectionSchedule') or {}).get('starts') or {})
        main = _time(starts.get('main')) or _time(event.get('date'))
        if not main:
            continue
        first = min([t for t in (_time(v) for v in starts.values()) if t] or [main])
        if first - BEFORE <= now <= main + AFTER:
            return event
    return None


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--events', default=str(ROOT / 'assets/data/ufc-events.json'))
    parser.add_argument('--github-output', action='store_true')
    parser.add_argument('--now', help='ISO time, for tests')
    args = parser.parse_args(argv)
    now = _time(args.now) if args.now else datetime.now(timezone.utc)
    try:
        events = json.loads(Path(args.events).read_text(encoding='utf-8')).get('events') or []
    except (OSError, ValueError, AttributeError):
        events = []  # Without data nothing is blocked: better to publish than to stop the site updating.
    card = live_card(events, now)
    if card:
        print(f"Velada en curso ({card.get('title') or card.get('id')}): no se publican datos hasta que termine.")
    else:
        print('Ninguna velada en curso: se puede publicar.')
    if args.github_output and os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            output.write(f"live={'true' if card else 'false'}\n")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
