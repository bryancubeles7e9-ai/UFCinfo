"""Eurosport España summaries of the last card, on the site minutes after they are uploaded.

The daily video search (scripts/sync-fight-videos.py, GitHub Actions) links them for good, but GitHub starts it
hours late. So for four days after each official card the server reads the channel's public feed (no key, the
15 latest uploads) every five minutes, links each summary to its bout with the same rules as the daily search
(both fighters of a bout of that card, «resumen» in the title, not an interview or a preview) and keeps it in the
database, so a restart or a redeploy does not lose it. /api/recent-videos serves them; the page adds them to
fight-videos.json until the daily search has them too.
"""
from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import threading
import time
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
CHANNEL = '@EurosportEspaña'
CHANNEL_ID = 'UCcDVs7ZH1I3Z1vKqjQuSBBg'
FEED = 'https://www.youtube.com/feeds/videos.xml?channel_id=' + CHANNEL_ID
WINDOW = timedelta(days=4)      # Summaries come out the morning after; a few more the next days.
EVERY = 300                     # Seconds between reads of the feed while a card is in its window.
NS = {'atom': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015'}
_spec = importlib.util.spec_from_file_location('sync_fight_videos', ROOT / 'scripts/sync-fight-videos.py')
_videos = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_videos)


def read_feed():
    with urlopen(Request(FEED, headers={'User-Agent': 'Mozilla/5.0 (UFCinfo summaries)'}), timeout=15) as response:
        return response.read(2_000_001).decode('utf-8', 'replace')


def parse_feed(text):
    """[{'id', 'title', 'publishedAt'}] of the feed's uploads (YouTube's Atom feed)."""
    videos = []
    for entry in ET.fromstring(text).findall('atom:entry', NS):
        video_id = (entry.findtext('yt:videoId', '', NS) or '').strip()
        title = (entry.findtext('atom:title', '', NS) or '').strip()
        published = (entry.findtext('atom:published', '', NS) or '').strip()
        try:
            stamp = datetime.fromisoformat(published.replace('Z', '+00:00')).astimezone(timezone.utc)
        except ValueError:
            continue
        if len(video_id) == 11 and title:
            videos.append({'id': video_id, 'title': title, 'publishedAt': stamp.strftime('%Y-%m-%dT%H:%M:%SZ')})
    return videos


class RecentSummaries:
    def __init__(self, events_file, database, read=read_feed, clock=time.time):
        self.events_file, self.database, self.read, self.clock = Path(events_file), database, read, clock
        self.lock, self.next_read, self.events, self.events_mtime = threading.Lock(), 0, [], None
        with database.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS recent_videos (
              video_id TEXT PRIMARY KEY, bout_key TEXT NOT NULL, event_id TEXT NOT NULL, title TEXT NOT NULL,
              published_at TEXT NOT NULL, found_at INTEGER NOT NULL)""")

    def cards(self):
        """Official cards (not cancelled or postponed) whose main card started in the last four days."""
        mtime = self.events_file.stat().st_mtime
        if mtime != self.events_mtime:
            self.events = json.loads(self.events_file.read_text())['events']
            self.events_mtime = mtime
        now = datetime.fromtimestamp(self.clock(), timezone.utc)
        return [e for e in self.events if e.get('type') == 'official' and e.get('status') not in ('cancelled', 'postponed')
                and now - WINDOW <= datetime.fromisoformat(e['date'].replace('Z', '+00:00')) <= now]

    def refresh(self):
        """Reads the feed when a card is in its window (at most every five minutes) and saves the new summaries.
        Returns how many were new; a feed that cannot be read is tried again on the next turn."""
        with self.lock:
            if self.clock() < self.next_read:
                return 0
            cards = self.cards()
            if not cards:
                return 0
            self.next_read = self.clock() + EVERY
            try:
                uploads = parse_feed(self.read())
            except (OSError, ValueError, ET.ParseError) as error:
                print(f'recent_summaries: feed not read ({type(error).__name__})', flush=True)
                return 0
            bouts = [{'event': e['id'], 'number': e.get('number'), 'date': e['date'], 'red': b['red'], 'blue': b['blue']}
                     for e in cards for b in e.get('bouts', []) if b.get('red') and b.get('blue')]
            new = 0
            with self.database.connect() as db:
                for video in uploads:
                    bout = _videos.match_summary(video['title'], video['publishedAt'], bouts)
                    if not bout:
                        continue
                    key = _videos.bout_key(bout['event'], bout['red'], bout['blue'])
                    saved = db.execute("INSERT OR IGNORE INTO recent_videos VALUES (?,?,?,?,?,?)",
                                       (video['id'], key, bout['event'], video['title'][:300], video['publishedAt'], int(self.clock())))
                    if saved.rowcount:
                        new += 1
                        print('recent_summary ' + json.dumps({'bout': key, 'video': video['id'], 'title': video['title']}, ensure_ascii=False), flush=True)
            return new

    def videos(self, days=14):
        """{bout key: [video]} in fight-videos.json's shape, for the summaries found in the last «days» days."""
        since = int(self.clock()) - days * 86400
        found = {}
        with self.database.connect() as db:
            for row in db.execute("SELECT * FROM recent_videos WHERE found_at>=? ORDER BY published_at", (since,)):
                found.setdefault(row['bout_key'], []).append({'id': row['video_id'], 'language': 'es', 'channel': CHANNEL,
                                                              'kind': 'summary', 'title': row['title'], 'publishedAt': row['published_at']})
        return found

    def start(self):
        """Background reader: every minute it checks whether a card is in its window and the feed is due."""
        def loop():
            while True:
                try:
                    self.refresh()
                except Exception as error:   # Never stop the reader over one bad turn.
                    print(f'recent_summaries: {type(error).__name__}', flush=True)
                time.sleep(60)
        threading.Thread(target=loop, name='recent-summaries', daemon=True).start()
