"""After a card: email only when results, Pick'em, records or Eurosport summaries are missing (card_followup.py)."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from server import Database
from card_followup import CardFollowup


class FakeCompetition:
    def __init__(self, database):
        self.database = database
    def leaderboard(self, scope):
        return {}


class CardFollowupTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.main = datetime(2026, 12, 13, 2, tzinfo=timezone.utc)
        self.bouts = [{'red': 'Charles Oliveira', 'blue': 'Diego Lopes', 'winner': 'Diego Lopes', 'method': 'KO/TKO'},
                      {'red': 'Alex Pereira', 'blue': 'Sergei Pavlovich', 'winner': None, 'method': ''}]
        self.write_card('scheduled')
        (self.data / 'fighter-records.json').write_text(json.dumps({'processedEventIds': []}))
        (self.data / 'fight-videos.json').write_text(json.dumps({'schemaVersion': 1, 'videos': {}}))
        self.database = Database(self.data / 'db.sqlite3')
        with self.database.connect() as db:
            db.execute("INSERT INTO users (id, username, salt, password, updated_at, email, email_verified) VALUES ('u1','Paco',?,?,0,'paco@example.test',1)", (b's', b'p'))
            db.execute("INSERT INTO users (id, username, salt, password, updated_at, email, email_verified) VALUES ('u2','Otro',?,?,0,'otro@example.test',1)", (b's', b'p'))
            db.executescript("CREATE TABLE pickem_events (id TEXT PRIMARY KEY, snapshot TEXT NOT NULL, closes_at REAL NOT NULL, locked INTEGER NOT NULL DEFAULT 0);")
        self.now = self.main + timedelta(hours=12)
        self.sent = []
        self.followup = CardFollowup(self.data, self.database, FakeCompetition(self.database), lambda: {'paco'},
                                     send=lambda to, subject, body: self.sent.append((to, subject, body)), clock=lambda: self.now.timestamp())

    def write_card(self, status):
        (self.data / 'ufc-events.json').write_text(json.dumps({'events': [{'id': 'ufc-335', 'title': 'UFC 335', 'type': 'official',
            'status': status, 'date': self.main.isoformat(), 'bouts': self.bouts}]}))

    def complete_everything(self):
        self.bouts[1].update(winner='Alex Pereira', method='Decision - Unanimous')
        self.write_card('completed')
        (self.data / 'fighter-records.json').write_text(json.dumps({'processedEventIds': ['ufc-335']}))
        (self.data / 'fight-videos.json').write_text(json.dumps({'videos': {'ufc-335|charles oliveira|diego lopes': [{'id': 'AAAAAAAAAAA', 'kind': 'summary'}]}}))

    def check(self):
        with mock.patch('builtins.print'):
            return self.followup.check()

    def test_nothing_before_thirteen_hours(self):
        self.assertEqual(self.check(), [])

    def test_missing_items_are_emailed_to_administrators_then_checked_again_a_day_later(self):
        self.now = self.main + timedelta(hours=13, minutes=5)
        with self.database.connect() as db:
            db.execute("INSERT INTO pickem_events VALUES ('ufc-335', ?, 0, 1)", (json.dumps({'status': 'scheduled', 'bouts': self.bouts}),))
        [(event, problems)] = self.check()
        self.assertEqual(event, 'ufc-335')
        self.assertEqual(len(problems), 4, problems)
        self.assertEqual([to for to, _, _ in self.sent], ['paco@example.test'], 'Only the administrators')
        self.assertIn('UFC 335', self.sent[0][1])
        self.assertIn("Pick'em", self.sent[0][2])
        self.assertEqual(self.check(), [], 'Once per check time')
        # A day later only the summary is still missing.
        self.complete_everything()
        (self.data / 'fight-videos.json').write_text(json.dumps({'videos': {}}))
        with self.database.connect() as db:
            db.execute("UPDATE pickem_events SET snapshot=?", (json.dumps({'status': 'completed', 'bouts': self.bouts}),))
        self.now = self.main + timedelta(hours=37, minutes=5)
        [(_, problems)] = self.check()
        self.assertEqual(problems, ['No se ha encontrado ningún resumen de Eurosport de esta velada.'])
        self.assertIn('segunda revisión', self.sent[-1][2])

    def test_all_fine_sends_nothing_and_skips_the_second_check(self):
        self.complete_everything()
        self.now = self.main + timedelta(hours=13, minutes=5)
        self.assertEqual(self.check(), [('ufc-335', [])])
        self.assertEqual(self.sent, [])
        self.now = self.main + timedelta(hours=37, minutes=5)
        self.assertEqual(self.check(), [])

    def test_summary_found_by_the_server_counts(self):
        self.complete_everything()
        (self.data / 'fight-videos.json').write_text(json.dumps({'videos': {}}))
        with self.database.connect() as db:
            db.execute("CREATE TABLE recent_videos (video_id TEXT PRIMARY KEY, bout_key TEXT, event_id TEXT, title TEXT, published_at TEXT, found_at INTEGER)")
            db.execute("INSERT INTO recent_videos VALUES ('AAAAAAAAAAA','k','ufc-335','t','2026-12-13T10:00:00Z',0)")
        self.now = self.main + timedelta(hours=13, minutes=5)
        self.assertEqual(self.check(), [('ufc-335', [])])

    def test_old_cards_are_not_reviewed_when_the_server_starts(self):
        self.now = self.main + timedelta(days=5)
        self.assertEqual(self.check(), [])


if __name__ == '__main__':
    unittest.main()
