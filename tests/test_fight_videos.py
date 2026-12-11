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

    def test_rematch_numbers_and_lengths(self):
        bouts = [
            {'event': 'ufc-285', 'number': 285, 'date': '2023-03-05T03:00:00+00:00', 'red': 'Alexa Grasso', 'blue': 'Valentina Shevchenko', 'round': '4', 'time': '4:34'},
            {'event': 'nf-sep-2023', 'number': None, 'date': '2023-09-17T02:00:00+00:00', 'red': 'Alexa Grasso', 'blue': 'Valentina Shevchenko', 'round': '5', 'time': '5:00'},
            # Their fourth meeting; the first three were before 2023 and CageInfo does not know them.
            {'event': 'ufc-283', 'number': 283, 'date': '2023-01-22T03:00:00+00:00', 'red': 'Brandon Moreno', 'blue': 'Deiveson Figueiredo', 'round': '3', 'time': '5:00'},
            {'event': 'ufc-318', 'number': 318, 'date': '2025-07-20T03:00:00+00:00', 'red': 'Max Holloway', 'blue': 'Dustin Poirier', 'round': '5', 'time': '5:00'},
            {'event': 'ufc-291', 'number': 291, 'date': '2023-07-30T03:00:00+00:00', 'red': 'Dustin Poirier', 'blue': 'Justin Gaethje', 'round': '2', 'time': '1:00'},
        ]
        find = lambda title, minutes=None: (m.match(title, LATER, bouts, minutes and minutes * 60) or {}).get('event')
        self.assertEqual(find('Pelea Completa: Alexa Grasso vs Valentina Shevchenko 1'), 'ufc-285')
        self.assertEqual(find('Pelea Completa: Alexa Grasso vs Valentina Shevchenko 2'), 'nf-sep-2023')
        self.assertEqual(find('Grasso vs Shevchenko | FULL FIGHT'), 'nf-sep-2023')
        # A number above the meetings CageInfo knows: only the latest, and only if the video lasts like it.
        self.assertEqual(find('Max Holloway vs Dustin Poirier 3 | FULL FIGHT | UFC 326', 31), 'ufc-318')
        self.assertIsNone(find('Max Holloway vs Dustin Poirier 3 | FULL FIGHT | UFC 326'))
        self.assertIsNone(find('Deiveson Figueiredo vs Brandon Moreno 3 | FULL FIGHT | UFC 332', 27))   # The 25-minute third fight, not their 15-minute fourth.
        self.assertEqual(find('Tom Aspinall vs Curtis Blaydes 2 | FULL FIGHT', 6), None)   # Not in these bouts.
        # Their first fight (2018) went four rounds: the 6-minute UFC 291 bout cannot be that video.
        self.assertIsNone(find('Dustin Poirier vs Justin Gaethje 1 | FULL FIGHT', 26))
        self.assertEqual(find('Dustin Poirier vs Justin Gaethje 2 | FULL FIGHT', 9), 'ufc-291')
        self.assertEqual(find('Poirier vs Gaethje | FULL FIGHT', 9), 'ufc-291')
        self.assertIsNone(find('Poirier vs Gaethje | FULL FIGHT', 3))                   # Shorter than the fight.

    def test_older_rematch_numbers_are_dropped(self):
        bouts = [{'event': 'ufc-318', 'number': 318, 'date': '2025-07-20T03:00:00+00:00', 'red': 'Max Holloway', 'blue': 'Dustin Poirier', 'round': '5', 'time': '4:44'}]
        guesses = []
        for video, title in [('v3', 'Max Holloway vs Dustin Poirier 3 | FULL FIGHT | UFC 326'), ('v2', '#UFC329 Pelea Gratis: Holloway vs. Poirier 2')]:
            bout, number = m.match_details(title, LATER, bouts, 28 * 60)
            self.assertEqual(bout['event'], 'ufc-318')
            guesses.append((video, bout, number))
        self.assertEqual(m.settle_rematches(guesses), {'v2'})       # Their second fight was in 2019.
        self.assertEqual(m.settle_rematches(guesses[1:]), set())    # Alone, nothing contradicts it.

    def test_eurosport_summaries(self):
        bouts = [
            {'event': 'qatar', 'number': None, 'date': '2026-11-21T18:00:00+00:00', 'red': 'Jiří Procházka', 'blue': 'Navajo Stirling'},
            {'event': 'ufc-303', 'number': 303, 'date': '2024-06-30T02:00:00+00:00', 'red': 'Alex Pereira', 'blue': 'Jiří Procházka'},
            {'event': 'ufc-320', 'number': 320, 'date': '2025-10-05T02:00:00+00:00', 'red': 'Jiří Procházka', 'blue': 'Alex Pereira'},
        ]
        summary = lambda title, published='2026-11-23T10:00:00Z', minutes=6: (m.match_summary(title, published, bouts, minutes * 60) or {}).get('event')
        self.assertEqual(summary('Jiri PROCHAZKA vs Navajo STIRLING | RESUMEN EN ESPAÑOL Y HIGHLIGHTS | Combate estelar de UFC'), 'qatar')
        # A rematch is the meeting of the days before the summary.
        self.assertEqual(summary('Alex PEREIRA vs Jiri PROCHAZKA | RESUMEN EN ESPAÑOL Y HIGHLIGHTS', '2025-10-07T10:00:00Z'), 'ufc-320')
        self.assertIsNone(summary('Alex PEREIRA vs Jiri PROCHAZKA | RESUMEN EN ESPAÑOL Y HIGHLIGHTS', '2026-01-07T10:00:00Z'))   # Too late to tell.
        self.assertIsNone(summary('ENTREVISTA: Prochazka vs Stirling, el resumen de la semana'))
        self.assertIsNone(summary('Jiri PROCHAZKA vs Navajo STIRLING | RESUMEN EN ESPAÑOL Y HIGHLIGHTS', minutes=90))
        self.assertIsNone(summary('Jiri PROCHAZKA vs Navajo STIRLING | Combate estelar de UFC'))   # Not a summary.

    def test_names_must_really_match(self):
        bouts = [
            {'event': 'nf-apr-2024', 'number': None, 'date': '2024-04-28T00:00:00+00:00', 'red': 'Ariane da Silva', 'blue': 'Karine Silva'},
            {'event': 'nf-apr-2025', 'number': None, 'date': '2025-04-27T00:00:00+00:00', 'red': 'Abus Magomedov', 'blue': 'Michel Pereira'},
            {'event': 'ufc-286', 'number': 286, 'date': '2023-03-19T00:00:00+00:00', 'red': 'Marvin Vettori', 'blue': 'Roman Dolidze'},
            {'event': 'nf-mar-2025', 'number': None, 'date': '2025-03-16T00:00:00+00:00', 'red': 'Roman Dolidze', 'blue': 'Marvin Vettori'},
            {'event': 'ufc-300', 'number': 300, 'date': '2024-04-14T00:00:00+00:00', 'red': 'Justin Gaethje', 'blue': 'Max Holloway'},
            {'event': 'ufc-299', 'number': 299, 'date': '2024-03-10T00:00:00+00:00', 'red': "Sean O'Malley", 'blue': 'Marlon Vera'},
            {'event': 'nf-mar-2024', 'number': None, 'date': '2024-03-03T00:00:00+00:00', 'red': 'Abdul-Kareem Al-Selwady', 'blue': 'Loik Radzhabov'},
            {'event': 'ufc-309', 'number': 309, 'date': '2024-11-17T00:00:00+00:00', 'red': 'Mauricio Ruffy', 'blue': 'James Llontop'},
        ]
        find = lambda title: (m.match(title, LATER, bouts) or {}).get('event')
        self.assertIsNone(find('Кейн Веласкес vs Бигфут Силва 2 | Полный бой'))
        self.assertIsNone(find('Anderson Silva vs Nick Diaz | FULL FIGHT | UFC Classics'))
        self.assertIsNone(find('Magomed Ankalaev vs Alex Pereira 1 | FULL FIGHT | UFC 320'))
        self.assertEqual(find('#UFCVegas104 Pelea Completa: Marvin Vettori VS Roman Dolidze #1'), 'ufc-286')
        self.assertEqual(find('GOAT KNOCKOUT 🚨 Holloway vs Gaethje | FULL FIGHT'), 'ufc-300')
        self.assertEqual(find("Sean O'Malley vs Marlon 'Chito' Vera | FULL FIGHT | UFC 316"), 'ufc-299')
        self.assertEqual(find('Лоик Раджабов vs Абдул-Карим Аль-Сельвади | Полный бой'), 'nf-mar-2024')
        self.assertEqual(find('Маурисио Руффи vs Джеймс Ллонтоп | Полный бой'), 'ufc-309')
        self.assertEqual(find('Mauricio Ruffy vs James Llontop: Pelea Gratis | UFC Qatar'), 'ufc-309')
        self.assertEqual(find('Luta Grátis | Mauricio Ruffy x James Llontop'), 'ufc-309')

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
                return {'items': [{'id': v, 'status': {'privacyStatus': 'private' if v in self.private else 'public', 'embeddable': True},
                                   'contentDetails': {'duration': 'PT21M5S'}} for v in params['id'].split(',')]}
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

    def test_lengths(self):
        self.assertEqual(m.iso_seconds('PT1H2M3S'), 3723)
        self.assertEqual(m.iso_seconds('PT21M'), 1260)
        self.assertIsNone(m.iso_seconds(''))

    def test_without_key_nothing_changes(self):
        import os
        os.environ.pop('YOUTUBE_API_KEY')
        self.assertEqual(m.main(), 0)
        self.assertFalse(self.target.exists())


class RegionRestrictionTest(unittest.TestCase):
    def test_region_rule_keeps_youtube_country_lists(self):
        self.assertIsNone(m.region_rule(None))
        self.assertIsNone(m.region_rule({'blocked': []}))
        self.assertEqual(m.region_rule({'blocked': ['FR', 'ES', 'ES', 'xx', 3]}), {'blocked': ['ES', 'FR']})
        self.assertEqual(m.region_rule({'allowed': ['US', 'MX']}), {'allowed': ['MX', 'US']})
        self.assertEqual(m.region_rule({'allowed': []}), {'allowed': []})   # Plays nowhere.

    def test_every_run_refreshes_the_rule(self):
        found = {'ufc-308|a|b': [{'id': 'aaaaaaaaaaa', 'blocked': ['ES']}, {'id': 'bbbbbbbbbbb'}]}
        m.apply_regions(found, {'aaaaaaaaaaa': None, 'bbbbbbbbbbb': {'allowed': ['US']}})
        self.assertEqual(found['ufc-308|a|b'], [{'id': 'aaaaaaaaaaa'}, {'id': 'bbbbbbbbbbb', 'allowed': ['US']}])


class PlayableTest(unittest.TestCase):
    def test_only_videos_that_play_inside_the_site_are_kept(self):
        def item(vid, **extra):
            status = {'privacyStatus': 'public', 'embeddable': True, 'uploadStatus': 'processed', **extra.pop('status', {})}
            return {'id': vid, 'status': status, 'contentDetails': {'duration': 'PT15M', **extra}}
        items = [item('ok'), item('age', contentRating={'ytRating': 'ytAgeRestricted'}), item('noembed', status={'embeddable': False}),
                 item('private', status={'privacyStatus': 'unlisted'}), item('processing', status={'uploadStatus': 'uploaded'}),
                 item('region', regionRestriction={'allowed': ['BR']})]
        original = m.api
        m.api = lambda *args, **kwargs: {'items': items}
        try:
            regions = {}
            found = m.details(['ok', 'age', 'noembed', 'private', 'processing', 'region'], 'key', regions)
        finally:
            m.api = original
        self.assertEqual(found, {'ok': 900, 'region': 900})
        self.assertEqual(regions, {'ok': None, 'region': {'allowed': ['BR']}})


class BackfillTest(unittest.TestCase):
    def test_months_cover_since_to_the_oldest_upload_read(self):
        windows = m.months_between('2018-01-01', '2018-03-14T10:00:00Z')
        self.assertEqual(windows, [('2018-01-01T00:00:00Z', '2018-02-01T00:00:00Z'), ('2018-02-01T00:00:00Z', '2018-03-01T00:00:00Z'),
                                   ('2018-03-01T00:00:00Z', '2018-04-01T00:00:00Z')])
        self.assertEqual(m.months_between('2018-12-01', '2019-01-02')[-1], ('2019-01-01T00:00:00Z', '2019-02-01T00:00:00Z'))

    def test_search_returns_older_uploads_once_with_plain_titles(self):
        calls = []
        def api(path, key, **params):
            calls.append(params)
            if params.get('pageToken'):
                return {'items': [{'id': {'videoId': 'dup'}, 'snippet': {'title': 'Dup', 'publishedAt': '2018-01-20T00:00:00Z'}}]}
            return {'nextPageToken': 'p2', 'items': [
                {'id': {'videoId': 'a'}, 'snippet': {'title': 'Free Fight: Whittaker vs Romero 2 &amp; more', 'publishedAt': '2018-01-10T00:00:00Z'}},
                {'id': {'videoId': 'dup'}, 'snippet': {'title': 'Dup', 'publishedAt': '2018-01-20T00:00:00Z'}},
                {'id': {'videoId': 'late'}, 'snippet': {'title': 'Already listed', 'publishedAt': '2018-02-01T00:00:00Z'}}]}
        original, since = m.api, m.SINCE
        m.api, m.SINCE = api, '2018-01-01'
        try:
            found = list(m.backfill('UC1', '2018-01-31T00:00:00Z', 'key'))
        finally:
            m.api, m.SINCE = original, since
        self.assertEqual([v['id'] for v in found], ['a', 'dup'])
        self.assertEqual(found[0]['title'], 'Free Fight: Whittaker vs Romero 2 & more')
        self.assertEqual(calls[0]['channelId'], 'UC1')
        self.assertEqual(calls[0]['publishedAfter'], '2018-01-01T00:00:00Z')
