import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('video_bouts', ROOT / 'scripts/import-video-bouts.py')
video_bouts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(video_bouts)


class VideoBoutsTest(unittest.TestCase):
    def test_listing_follows_pages_until_older_seasons(self):
        pages = {
            0: '<a href="/event/ufc-322">x</a><a href="/event/ufc-fight-night-phoenix-2019">y</a><div data-main-card-timestamp="1550448000">',
            1: '<a href="https://www.ufc.com/event/ufc-fight-night-brooklyn-jan-19-2019?x">z</a><div data-main-card-timestamp="1547942400">',
            2: '<a href="/event/ufc-219">old</a><div data-main-card-timestamp="1514592000">',
            3: '<a href="/event/never-read">-</a>',
        }
        slugs = video_bouts.listing_slugs(lambda n: pages.get(n, ''), log=lambda *_: None)
        self.assertEqual(slugs, ['ufc-322', 'ufc-fight-night-phoenix-2019', 'ufc-fight-night-brooklyn-jan-19-2019', 'ufc-219'])

    def test_candidates_keep_only_cards_that_may_be_2018_to_2020(self):
        keep = video_bouts.candidates(['ufc-322', 'ufc-fight-night-phoenix-2019', 'ufc-fight-night-march-08-2025',
                                       'ufc-fight-night-london-2017', 'ufc-fight-night-boston'])
        self.assertIn('ufc-fight-night-phoenix-2019', keep)
        self.assertIn('ufc-fight-night-boston', keep)          # No year in the address: read it to know.
        self.assertIn('ufc-245', keep)                          # Numbered cards of those years are always tried.
        for slug in ('ufc-322', 'ufc-fight-night-march-08-2025', 'ufc-fight-night-london-2017'):
            self.assertNotIn(slug, keep)

    def test_only_bouts_with_a_catalogue_fighter_are_kept(self):
        cards = [{'id': 'ufc-245', 'number': 245, 'title': 'UFC 245', 'date': '2019-12-15T03:00:00+00:00', 'bouts': [
            {'red': 'Kamaru Usman', 'blue': 'Colby Covington', 'round': '5', 'time': '4:10'},
            {'red': 'Someone Else', 'blue': 'Another One', 'round': '', 'time': ''},
            {'red': 'Alexander Volkanovski', 'blue': 'Max Holloway', 'round': '', 'time': ''}]}]
        data = video_bouts.build(cards, {'Kamaru Usman': True, 'Alexander Volkanovski': True})
        self.assertEqual(data['events'][0]['number'], 245)
        self.assertEqual(data['events'][0]['bouts'], [
            {'red': 'Kamaru Usman', 'blue': 'Colby Covington', 'round': '5', 'time': '4:10'},
            {'red': 'Alexander Volkanovski', 'blue': 'Max Holloway'}])   # No round or time published: none saved.

    def test_incomplete_years_are_refused(self):
        cards = [{'date': f'{y}-05-01T00:00:00+00:00'} for y in (2018, 2019, 2020) for _ in range(30)]
        self.assertEqual(video_bouts.check(cards), [])
        self.assertTrue(video_bouts.check(cards[:-1]))

    def test_catalogue_lookup_uses_the_site_directory(self):
        matches = video_bouts.catalogue_matches(['Ilia Topuria', 'Nadie Inventado'])
        self.assertEqual(matches, {'Ilia Topuria': True, 'Nadie Inventado': False})


if __name__ == '__main__':
    unittest.main()
