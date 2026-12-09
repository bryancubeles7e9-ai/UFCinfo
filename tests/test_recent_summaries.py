"""Eurosport summaries found by the server in the days after a card (recent_summaries.py) and /api/recent-videos."""
from datetime import datetime, timedelta, timezone
import http.client
import importlib.util
import json
from pathlib import Path
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest import mock
from urllib.error import HTTPError

import recent_summaries
from recent_summaries import RecentSummaries, parse_feed
import server
from server import Database, fighter_ids, make_handler

ROOT = Path(__file__).resolve().parents[1]


def feed(*entries):
    """YouTube's Atom feed of a channel, with the given (id, title, published) uploads."""
    items = ''.join(f"""<entry><id>yt:video:{i}</id><yt:videoId>{i}</yt:videoId><yt:channelId>UCcDVs7ZH1I3Z1vKqjQuSBBg</yt:channelId>
      <title>{t}</title><link rel="alternate" href="https://www.youtube.com/watch?v={i}"/><author><name>Eurosport España</name></author>
      <published>{p}</published><updated>{p}</updated></entry>""" for i, t, p in entries)
    return ('<?xml version="1.0" encoding="UTF-8"?><feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" '
            'xmlns:media="http://search.yahoo.com/mrss/" xmlns="http://www.w3.org/2005/Atom"><title>Eurosport España</title>' + items + '</feed>')


class RecentSummariesTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.events = Path(self.directory.name) / 'events.json'
        self.now = datetime(2026, 12, 6, 13, 0, tzinfo=timezone.utc)
        self.events.write_text(json.dumps({'events': [
            # Last night's card, official results not confirmed yet.
            {'id': 'ufc-fight-night-december-05-2026', 'type': 'official', 'status': 'scheduled', 'date': '2026-12-06T03:00:00Z',
             'bouts': [{'red': 'Israel Adesanya', 'blue': 'Roman Kopylov'}, {'red': 'Hecher Sosa', 'blue': 'Abdul Hussein'}]},
            {'id': 'ufc-old', 'type': 'official', 'status': 'completed', 'date': '2026-11-01T03:00:00Z',
             'bouts': [{'red': 'Renato Moicano', 'blue': 'Tom Nolan'}]}]}))
        self.database = Database(Path(self.directory.name) / 'accounts.sqlite3')
        self.reads = 0
        self.page = feed(('AAAAAAAAAAA', 'Roman KOPYLOV vs Israel ADESANYA | RESUMEN EN ESPAÑOL Y HIGHLIGHTS | Combate estelar', '2026-12-06T12:34:00+00:00'),
                         ('BBBBBBBBBBB', 'Adesanya, ENTREVISTA tras el combate | RESUMEN', '2026-12-06T12:40:00+00:00'),
                         ('CCCCCCCCCCC', 'Alcaraz vs Sinner | RESUMEN EN ESPAÑOL | ATP Finals', '2026-12-06T11:00:00+00:00'),
                         ('DDDDDDDDDDD', 'Renato MOICANO vs Tom NOLAN | RESUMEN EN ESPAÑOL', '2026-12-06T10:00:00+00:00'))

        def read():
            self.reads += 1
            return self.page
        self.clock = [self.now.timestamp()]
        self.summaries = RecentSummaries(self.events, self.database, read=read, clock=lambda: self.clock[0])

    def test_feed_parsed(self):
        videos = parse_feed(self.page)
        self.assertEqual([v['id'] for v in videos], ['AAAAAAAAAAA', 'BBBBBBBBBBB', 'CCCCCCCCCCC', 'DDDDDDDDDDD'])
        self.assertEqual(videos[0]['publishedAt'], '2026-12-06T12:34:00Z')

    def test_summary_of_the_card_linked_at_once(self):
        self.assertEqual(self.summaries.refresh(), 1)
        videos = self.summaries.videos()
        key = 'ufc-fight-night-december-05-2026|israel adesanya|roman kopylov'
        self.assertEqual(list(videos), [key])     # Not the interview, tennis or a card outside the window.
        self.assertEqual(videos[key][0], {'id': 'AAAAAAAAAAA', 'language': 'es', 'channel': '@EurosportEspaña', 'kind': 'summary',
                                          'title': 'Roman KOPYLOV vs Israel ADESANYA | RESUMEN EN ESPAÑOL Y HIGHLIGHTS | Combate estelar',
                                          'publishedAt': '2026-12-06T12:34:00Z'})
        # The key is the one the page and the daily search use.
        spec = importlib.util.spec_from_file_location('sfv', ROOT / 'scripts/sync-fight-videos.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(module.bout_key('ufc-fight-night-december-05-2026', 'Israel Adesanya', 'Roman Kopylov'), key)

    def test_read_every_five_minutes_and_kept_after_restart(self):
        self.summaries.refresh()
        self.summaries.refresh()
        self.assertEqual(self.reads, 1)
        self.page = feed(('EEEEEEEEEEE', 'Hecher SOSA vs Abdul HUSSEIN | RESUMEN EN ESPAÑOL Y HIGHLIGHTS', '2026-12-06T13:02:00+00:00'))
        self.clock[0] += 301
        self.assertEqual(self.summaries.refresh(), 1)
        # A redeploy: a new reader over the same database still has both, though the feed no longer lists the first.
        again = RecentSummaries(self.events, self.database, read=lambda: self.page, clock=lambda: self.clock[0])
        self.assertEqual(len(again.videos()), 2)

    def test_nothing_read_outside_the_window(self):
        self.clock[0] = (self.now + timedelta(days=5)).timestamp()
        self.assertEqual(self.summaries.refresh(), 0)
        self.assertEqual(self.reads, 0)

    def test_feed_error_kept_quiet(self):
        def broken():
            raise OSError('offline')
        reader = RecentSummaries(self.events, self.database, read=broken, clock=lambda: self.clock[0])
        with mock.patch('builtins.print'):
            self.assertEqual(reader.refresh(), 0)
        self.assertEqual(reader.videos(), {})


class RecentVideosRouteTests(unittest.TestCase):
    def test_route_public(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Database(Path(directory) / 'accounts.sqlite3')
            handler = make_handler(database, 'http://127.0.0.1:1', fighter_ids())
            handler.log_message = lambda *args: None
            with database.connect() as db:
                db.execute("INSERT INTO recent_videos VALUES ('AAAAAAAAAAA','e|a|b','e','A vs B | RESUMEN','2026-12-06T12:00:00Z',strftime('%s','now'))")
            httpd = ThreadingHTTPServer(('127.0.0.1', 0), handler)
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                conn = http.client.HTTPConnection('127.0.0.1', httpd.server_port, timeout=10)
                conn.request('GET', '/api/recent-videos', headers={'Host': '127.0.0.1:1'})
                response = conn.getresponse()
                body = json.loads(response.read())
                self.assertEqual(response.status, 200)
                self.assertEqual(body['videos']['e|a|b'][0]['id'], 'AAAAAAAAAAA')
            finally:
                httpd.shutdown()
                httpd.server_close()
                thread.join()


class DailySearchTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('sfv_retry', ROOT / 'scripts/sync-fight-videos.py')
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)

    def test_youtube_500_retried(self):
        calls = []

        class Answer:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, *args): return b'{"items": []}'

        def opener(request, timeout):
            calls.append(1)
            if len(calls) < 3:
                raise HTTPError('https://example.invalid', 500, 'error', {}, None)
            return Answer()
        with mock.patch.object(self.module, 'urlopen', opener), mock.patch.object(self.module.time, 'sleep'), mock.patch('builtins.print'):
            self.assertEqual(self.module.api('playlistItems', 'k', playlistId='x'), {'items': []})
        self.assertEqual(len(calls), 3)

    def test_youtube_403_not_retried(self):
        calls = []

        def opener(request, timeout):
            calls.append(1)
            raise HTTPError('https://example.invalid', 403, 'quota', {}, None)
        with mock.patch.object(self.module, 'urlopen', opener), mock.patch.object(self.module.time, 'sleep'):
            with self.assertRaises(RuntimeError):
                self.module.api('playlistItems', 'k', playlistId='x')
        self.assertEqual(len(calls), 1)


if __name__ == '__main__':
    unittest.main()
