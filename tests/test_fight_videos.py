"""Full fights from the official UFC channels are linked to the right bout, and nothing else is."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('videos', Path(__file__).resolve().parents[1] / 'scripts/sync-fight-videos.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

BOUTS = [
    {'event': 'ufc-302', 'number': 302, 'date': '2024-06-02T02:00:00+00:00', 'red': 'Islam Makhachev', 'blue': 'Dustin Poirier'},
    {'event': 'ufc-308', 'number': 308, 'date': '2024-10-26T18:00:00+00:00', 'red': 'Ilia Topuria', 'blue': 'Max Holloway'},
    {'event': 'ufc-313', 'number': 313, 'date': '2025-03-09T03:00:00+00:00', 'red': 'Magomed Ankalaev', 'blue': 'Alex Pereira'},
    {'event': 'ufc-320', 'number': 320, 'date': '2025-10-05T03:00:00+00:00', 'red': 'Magomed Ankalaev', 'blue': 'Alex Pereira'},
    {'event': 'ufc-323', 'number': 323, 'date': '2025-12-07T03:00:00+00:00', 'red': 'Joshua Van', 'blue': 'Alexandre Pantoja'},
    {'event': 'ufc-306', 'number': 306, 'date': '2024-09-15T03:00:00+00:00', 'red': "Sean O'Malley", 'blue': 'Merab Dvalishvili'},
]
LATER = '2026-11-01T12:00:00Z'


class FightVideoTests(unittest.TestCase):
    def find(self, title, published=LATER):
        bout = m.match(title, published, BOUTS)
        return bout and bout['event']

    def test_full_fights_in_every_language(self):
        self.assertEqual(self.find('Free Fight: Islam Makhachev vs Dustin Poirier'), 'ufc-302')
        self.assertEqual(self.find('Ilia Topuria vs Max Holloway | FULL FIGHT | UFC 308'), 'ufc-308')
        self.assertEqual(self.find('Pelea Completa: Topuria vs Holloway'), 'ufc-308')
        self.assertEqual(self.find('Luta Completa | Merab Dvalishvili x Sean O’Malley'), 'ufc-306')
        self.assertEqual(self.find('ПОЛНЫЙ БОЙ | Алекс Перейра vs Магомед Анкалаев | UFC 313'), 'ufc-313')
        # Western names transliterate too loosely into Cyrillic (Пуарье ≠ Poirier): no link rather than a wrong one.
        self.assertIsNone(self.find('ПОЛНЫЙ БОЙ | Ислам Махачев vs Дастин Пуарье'))
        self.assertEqual(self.find('Free Fight: Joshua Van vs Alexandre Pantoja'), 'ufc-323')

    def test_rematches(self):
        self.assertEqual(self.find('Free Fight: Pereira vs Ankalaev 1 | UFC 313'), 'ufc-313')
        self.assertEqual(self.find('Free Fight: Pereira vs Ankalaev'), 'ufc-320')          # The latest meeting.
        self.assertEqual(self.find('Free Fight: Pereira vs Ankalaev', '2025-06-01T00:00:00Z'), 'ufc-313')   # Only the first had happened.

    def test_not_full_fights_or_not_ours(self):
        for title in ['Islam Makhachev vs Dustin Poirier Highlights', 'UFC 308: Topuria vs Holloway Press Conference',
                      'Free Fight Top 5 finishes', 'Makhachev vs Poirier | Embedded', 'Free Fight: Jon Jones vs Daniel Cormier',
                      'Topuria vs Holloway Full Fight Breakdown', 'Free Fight: Makhachev vs Holloway']:
            self.assertIsNone(self.find(title), title)
        self.assertIsNone(self.find('Free Fight: Islam Makhachev vs Dustin Poirier', '2024-05-01T00:00:00Z'))   # Before the bout.

    def test_same_key_on_both_sides(self):
        self.assertEqual(m.bout_key('ufc-306', "Sean O'Malley", 'Merab Dvalishvili'), m.bout_key('ufc-306', 'Merab Dvalishvili', 'Sean O’Malley'))
        self.assertEqual(m.bout_key('e', 'José Souza', 'A'), m.bout_key('e', 'A', 'Jose Souza'))


if __name__ == '__main__':
    unittest.main()


class FightVideoSyncTests(unittest.TestCase):
    """The whole daily run against a fake YouTube API."""
    def setUp(self):
        import tempfile, os, json
        self.folder = tempfile.TemporaryDirectory()
        self.target = Path(self.folder.name) / 'fight-videos.json'
        self.original = (m.TARGET, m.api, m.load_bouts, dict(m.CHANNELS))
        m.TARGET, m.load_bouts = self.target, lambda: BOUTS
        m.CHANNELS.clear(); m.CHANNELS.update({'@ufc': 'en', '@UFCEspanol': 'es'})
        os.environ['YOUTUBE_API_KEY'] = 'test-key'
        self.private = set()
        self.broken = set()
        uploads = {'UU-en': [('vid-en-0001', 'Free Fight: Islam Makhachev vs Dustin Poirier', '2025-01-10T00:00:00Z'),
                             ('vid-en-0002', 'UFC 308 Press Conference', '2024-10-24T00:00:00Z'),
                             ('vid-en-0003', 'Old fight', '2022-06-01T00:00:00Z')],
                   'UU-es': [('vid-es-0001', 'Pelea Completa: Topuria vs Holloway', '2025-02-01T00:00:00Z')]}
        def fake(path, key, **params):
            if path == 'channels':
                handle = params['forHandle']
                if handle in self.broken:
                    return {'items': []}
                suffix = {'@ufc': 'en', '@UFCEspanol': 'es'}[handle]
                return {'items': [{'id': 'UC' + suffix, 'snippet': {'title': 'UFC ' + suffix}, 'contentDetails': {'relatedPlaylists': {'uploads': 'UU-' + suffix}}}]}
            if path == 'playlistItems':
                return {'items': [{'snippet': {'title': t, 'publishedAt': d, 'resourceId': {'videoId': v}}} for v, t, d in uploads[params['playlistId']]]}
            if path == 'videos':
                return {'items': [{'id': v, 'status': {'privacyStatus': 'private' if v in self.private else 'public', 'embeddable': True}} for v in params['id'].split(',')]}
            raise AssertionError(path)
        m.api = fake

    def tearDown(self):
        import os
        m.TARGET, m.api, m.load_bouts, channels = self.original
        m.CHANNELS.clear(); m.CHANNELS.update(channels)
        os.environ.pop('YOUTUBE_API_KEY', None)
        self.folder.cleanup()

    def saved(self):
        import json
        return json.loads(self.target.read_text())['videos']

    def test_daily_run(self):
        self.assertEqual(m.main(), 0)
        videos = self.saved()
        self.assertEqual(sorted(v['id'] for vs in videos.values() for v in vs), ['vid-en-0001', 'vid-es-0001'])
        self.assertEqual(videos[m.bout_key('ufc-308', 'Ilia Topuria', 'Max Holloway')][0]['language'], 'es')
        # Nothing new: the file is not rewritten.
        stamp = self.target.stat().st_mtime_ns
        self.assertEqual(m.main(), 0)
        self.assertEqual(self.target.stat().st_mtime_ns, stamp)
        # A channel that cannot be read keeps its saved videos; a private video is dropped.
        self.broken.add('@UFCEspanol')
        self.private.add('vid-en-0001')
        self.assertEqual(m.main(), 0)
        self.assertEqual([v['id'] for vs in self.saved().values() for v in vs], ['vid-es-0001'])

    def test_without_key_nothing_changes(self):
        import os
        os.environ.pop('YOUTUBE_API_KEY')
        self.assertEqual(m.main(), 0)
        self.assertFalse(self.target.exists())
