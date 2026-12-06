"""Results of a card while it is being fought, read from its official UFC.com page.

The saved data only takes a card's results once all of them are in (scripts/reconcile-official-results.py), so
during the event the site asks the server here instead: no file changes and no redeploy for each bout. Only cards
of the current feed within their event window can be asked for, and UFC.com is read at most once every two minutes
per card (a failed read is retried after one minute and the last good answer is kept meanwhile).
"""
from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import threading
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
UFC = 'https://www.ufc.com/event/'
_spec = importlib.util.spec_from_file_location('history_year', ROOT / 'scripts/import-history-year.py')
_history = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_history)


def read_page(slug):
    with urlopen(Request(UFC + slug, headers={'User-Agent': 'Mozilla/5.0 (UFCinfo live results)'}), timeout=15) as response:
        return response.read(3_000_001).decode('utf-8', 'replace')


def finished_bouts(page, event):
    """Bouts of the page with a complete official result (winner, draw or no contest), in the feed's shape."""
    year = int(event['date'][:4])
    parsed = _history.parse_event(page, event['id'], year, lenient=True, live=True)
    card = (parsed or {}).get('event') or {}
    results = []
    for bout in card.get('bouts', []):
        if bout.get('winner') or bout.get('outcome') in ('Empate', 'Sin resultado (No contest)'):
            results.append({key: bout.get(key) for key in ('red', 'blue', 'winner', 'outcome', 'method', 'round', 'time')})
    return results


class LiveResults:
    def __init__(self, events_file, read=read_page, clock=time.time, ttl=120, retry=60):
        self.events_file, self.read, self.clock, self.ttl, self.retry = Path(events_file), read, clock, ttl, retry
        self.cache, self.lock, self.events, self.events_mtime = {}, threading.Lock(), {}, None

    def feed(self):
        """The current feed's cards by id (read again when the file changes)."""
        mtime = self.events_file.stat().st_mtime
        if mtime != self.events_mtime:
            self.events = {e['id']: e for e in json.loads(self.events_file.read_text())['events']}
            self.events_mtime = mtime
        return self.events

    def _pending(self, event_id, after, until):
        """The official card if it is not completed and now is between «after» and «until» from its main card."""
        event = self.feed().get(event_id)
        if not event or event.get('type') != 'official' or event.get('status') in ('completed', 'cancelled', 'postponed'):
            return None
        start = datetime.fromisoformat(event['date'].replace('Z', '+00:00'))
        now = datetime.fromtimestamp(self.clock(), timezone.utc)
        return event if start + after <= now <= start + until else None

    def live_event(self, event_id):
        """The card if it is in the current feed, not completed and within its event window."""
        return self._pending(event_id, timedelta(hours=-12), timedelta(hours=8))

    def provisional_event(self, event_id):
        """A card whose day is over but whose official results have not arrived yet (up to a week): the robot's
        results are shown as provisional meanwhile."""
        event = self._pending(event_id, timedelta(hours=8), timedelta(days=7))
        return event if event and not self.live_event(event_id) else None

    def recent_completed(self, days=14):
        """Official cards completed in the last «days» days (to compare the robot's results with them)."""
        now = datetime.fromtimestamp(self.clock(), timezone.utc)
        return [e for e in self.feed().values() if e.get('type') == 'official' and e.get('status') == 'completed'
                and now - timedelta(days=days) <= datetime.fromisoformat(e['date'].replace('Z', '+00:00')) <= now]

    def results(self, event_id):
        """{'event', 'checkedAt', 'results'}; None if the card cannot be asked for now. Raises OSError/ValueError
        when UFC.com cannot be read and no earlier answer is kept."""
        event = self.live_event(event_id)
        if not event:
            return None
        with self.lock:
            cached = self.cache.get(event_id)
            if cached and cached['expires'] > self.clock():
                if cached.get('error') and not cached.get('payload'):
                    raise OSError(cached['error'])
                return cached['payload']
            try:
                payload = {'event': event_id, 'checkedAt': datetime.fromtimestamp(self.clock(), timezone.utc).isoformat(),
                           'results': finished_bouts(self.read(event_id), event)}
                self.cache[event_id] = {'expires': self.clock() + self.ttl, 'payload': payload}
                return payload
            except (OSError, ValueError) as error:
                previous = (cached or {}).get('payload')
                self.cache[event_id] = {'expires': self.clock() + self.retry, 'payload': previous, 'error': type(error).__name__}
                if previous:
                    return previous
                raise
