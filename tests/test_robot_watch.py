"""Email when a card is about to start and no robot of an administrator is connected (robot_watch.py)."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from server import Database
from robot_watch import RobotWatch


class RobotWatchTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.start = datetime(2026, 12, 12, 22, tzinfo=timezone.utc)   # Early prelims; main card 4 hours later.
        self.events = Path(self.folder.name) / 'events.json'
        self.events.write_text(json.dumps({'events': [
            {'id': 'ufc-335', 'title': 'UFC 335', 'type': 'official', 'status': 'scheduled', 'date': '2026-12-13T02:00:00+00:00',
             'sectionSchedule': {'starts': {'main': '2026-12-13T02:00:00+00:00', 'early-prelims': '2026-12-12T22:00:00+00:00'}}},
            {'id': 'ufc-cancelada', 'type': 'official', 'status': 'cancelled', 'date': '2026-12-12T20:00:00+00:00'}]}))
        self.database = Database(Path(self.folder.name) / 'db.sqlite3')
        with self.database.connect() as db:
            for user_id, name, email, verified in (('u1', 'Paco', 'paco@example.test', 1), ('u2', 'Otra', 'otra@example.test', 0),
                                                   ('u3', 'Visitante', 'v@example.test', 1)):
                db.execute("INSERT INTO users (id, username, salt, password, updated_at, email, email_verified) VALUES (?,?,?,?,?,?,?)",
                           (user_id, name, b's', b'p', 0, email, verified))
        self.now = self.start - timedelta(hours=4)
        self.sent = []
        self.watch = RobotWatch(self.events, self.database, lambda: {'paco', 'otra'},
                                send=lambda to, subject, body: self.sent.append((to, subject, body)), clock=lambda: self.now.timestamp())

    def connect_robot(self, user_id, seen):
        with self.database.connect() as db:
            db.execute("INSERT OR REPLACE INTO robot_tokens (token_hash, user_id, created_at, kind) VALUES (?,?,?,?)", ('t-' + user_id, user_id, 0, 'pc'))
            db.execute("""INSERT OR REPLACE INTO robot_status (user_id, name, kind, token_hash, last_seen) VALUES (?,?,?,?,?)""",
                       (user_id, 'Casa', 'pc', 't-' + user_id, int(seen.timestamp())))

    def check(self):
        with mock.patch('builtins.print'):
            return self.watch.check()

    def test_warns_once_per_card_from_three_hours_before(self):
        self.assertEqual(self.check(), [], 'Four hours before: too early')
        self.assertFalse(self.watch.card_state('u1')['warning'])
        self.now = self.start - timedelta(hours=2, minutes=55)
        self.assertEqual(sorted(self.check()), ['u1', 'u2'], 'Both administrators, not the visitor')
        self.assertEqual(len(self.sent), 1, 'Only the confirmed email gets a message')
        to, subject, body = self.sent[0]
        self.assertEqual(to, 'paco@example.test')
        self.assertIn('UFC 335', subject)
        self.assertIn('23:00', body)   # Spain's time.
        self.assertTrue(self.watch.card_state('u1')['warning'])
        self.now += timedelta(minutes=30)
        self.assertEqual(self.check(), [], 'Once per card')
        self.assertEqual(len(self.sent), 1)

    def test_a_connected_robot_means_no_warning(self):
        self.now = self.start - timedelta(hours=1)
        self.connect_robot('u1', self.now - timedelta(minutes=4))
        self.assertEqual(self.check(), ['u2'])
        self.assertFalse(self.watch.card_state('u1')['warning'])
        self.assertEqual(self.sent, [])

    def test_a_silent_robot_or_an_old_key_does_not_count(self):
        self.now = self.start - timedelta(hours=1)
        self.connect_robot('u1', self.now - timedelta(minutes=40))
        self.assertIn('u1', self.check())
        self.now = self.start - timedelta(minutes=50)
        with self.database.connect() as db:
            db.execute("DELETE FROM robot_alerts")
            db.execute("UPDATE robot_status SET last_seen=?", (int(self.now.timestamp()),))
            db.execute("DELETE FROM robot_tokens")   # Its key was replaced by a new download.
        self.assertIn('u1', self.check())

    def test_the_whole_main_card_is_watched(self):
        self.now = self.start + timedelta(hours=5)   # One hour into the main card: the robot went quiet.
        self.connect_robot('u1', self.now - timedelta(minutes=20))
        self.assertIn('u1', self.check())
        self.assertIn('está en marcha', self.sent[0][2])
        self.assertIn('systemctl restart ufcinfo-robot', self.sent[0][2])

    def test_public_state_for_the_github_watch(self):
        self.assertEqual(self.watch.public_state(), {'watching': False, 'card': 'ufc-335'})
        self.now = self.start + timedelta(hours=2)
        state = self.watch.public_state()
        self.assertEqual((state['watching'], state['card'], state['connected']), (True, 'ufc-335', False))
        self.connect_robot('u3', self.now)   # Not an administrator: does not count.
        self.assertFalse(self.watch.public_state()['connected'])
        self.connect_robot('u1', self.now - timedelta(minutes=5))
        self.assertTrue(self.watch.public_state()['connected'])
        self.assertNotIn('Paco', json.dumps(self.watch.public_state()))
        self.now = self.start + timedelta(hours=9, minutes=1)   # Five hours after the main card started.
        self.assertFalse(self.watch.public_state()['watching'])

    def test_after_the_card_or_without_cards_nothing_happens(self):
        self.now = self.start + timedelta(hours=9, minutes=1)
        self.assertEqual(self.check(), [])
        self.events.write_text('roto')
        self.assertIsNone(self.watch.card_state('u1'))
        self.assertEqual(self.check(), [])

    def test_email_failure_still_counts_as_warned(self):
        self.now = self.start - timedelta(hours=1)
        def broken(*_):
            raise OSError('sin correo')
        self.watch.send = broken
        self.assertEqual(sorted(self.check()), ['u1', 'u2'])
        self.assertEqual(self.check(), [])


if __name__ == '__main__':
    unittest.main()
