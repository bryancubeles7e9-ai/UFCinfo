"""Bouts and posters are matched to their card even when sources spell names differently."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
def load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
results = load('reconcile', 'reconcile-official-results.py')
posters = load('posters', 'sync-ufc-events.py')


class CardIdentityTests(unittest.TestCase):
    def test_same_bout_with_or_without_accents(self):
        self.assertEqual(results.pair({'red': 'Jonny Parsons', 'blue': 'José Souza'}), results.pair({'red': 'Jonny Parsons', 'blue': 'Jose Souza'}))
        self.assertEqual(results.pair({'red': 'Mantas Kondratavičius', 'blue': 'Andre Petroski'}), results.pair({'red': 'Andre Petroski', 'blue': 'Mantas Kondratavicius'}))
        self.assertNotEqual(results.pair({'red': 'A B', 'blue': 'C D'}), results.pair({'red': 'A B', 'blue': 'C E'}))

    def test_poster_of_a_bout_that_fell_through(self):
        card = {'bouts': [{'red': 'Waldo Cortes Acosta', 'blue': 'Johnny Walker'}, {'red': 'Kai Kara-France', 'blue': 'Amir Albazi'}]}
        art = 'https://www.ufc.com/images/2026-11/ufc-fight-night-{}-EVENT-ART.jpg'
        self.assertFalse(posters.poster_matches_card(art.format('bonfim-vs-brady').replace('EVENT-ART', 'TEMP-HERO'), card))
        self.assertTrue(posters.poster_matches_card(art.format('cortes-acosta-vs-walker'), card))
        self.assertTrue(posters.poster_matches_card(art.format('acosta-vs-walkr'), card))      # UFC typos are tolerated.
        self.assertTrue(posters.poster_matches_card(art.format('kara-france-vs-albazi'), card))
        self.assertTrue(posters.poster_matches_card('https://www.ufc.com/images/ufc-310-EVENT-ART.jpg', card))  # No names: nothing to compare.

    def test_rejected_poster_is_cleared(self):
        page = '<div class="c-hero__image"><img src="https://www.ufc.com/images/x/ufc-fight-night-bonfim-vs-brady-TEMP-HERO.jpg" alt="Bonfim vs Brady"></div>'
        event = {'id': 'e', 'bouts': [{'red': 'Waldo Cortes Acosta', 'blue': 'Johnny Walker'}],
                 'poster': 'assets/images/events/e.jpg', 'posterSource': 'https://www.ufc.com/images/x/ufc-fight-night-bonfim-vs-brady-TEMP-HERO.jpg', 'posterAlt': 'x'}
        posters.save_event_poster(event, page, Path('/nonexistent'), read_public=lambda *a: self.fail('must not download'))
        self.assertIsNone(event['poster'])


class OlderPosterTest(unittest.TestCase):
    """2021–2022 pages: the art is a <source srcset> named …-sg-hero, …-EVENT-HERO or just «a-vs-b»."""
    def parse(self, html):
        parser = posters.PosterParser()
        parser.feed(html)
        return parser.poster

    def test_source_srcset_in_the_header_is_read_and_the_larger_size_kept(self):
        html = ('<div class="c-hero__image"><picture><source srcset="https://ufc.com/images/styles/background_image_xl/s3/2022-01/'
                '012222-ufc-270-ngannou-vs-gane-sg-hero.jpeg?itok=a 1x, https://ufc.com/images/styles/background_image_xl_2x/s3/2022-01/'
                '012222-ufc-270-ngannou-vs-gane-sg-hero.jpeg?itok=b 2x"><img src="/themes/placeholder.png"></picture></div>')
        self.assertIn('background_image_xl_2x', self.parse(html)[0])

    def test_current_names_win_over_older_ones(self):
        html = ('<div class="c-hero__image"><source srcset="https://ufc.com/a/x-vs-y-sg-hero.jpg 1x">'
                '<img src="https://ufc.com/a/120626-x-vs-y-EVENT-ART.jpg"></div>')
        self.assertTrue(self.parse(html)[0].endswith('EVENT-ART.jpg'))

    def test_images_outside_the_header_or_generic_are_ignored(self):
        self.assertIsNone(self.parse('<img src="https://ufc.com/a/x-vs-y-sg-hero.jpg"><div class="c-hero__image"><img src="https://ufc.com/a/generic-octagon.jpg"></div>'))

    def test_older_names_still_check_the_headliners(self):
        card = {'bouts': [{'red': 'Alexander Volkanovski', 'blue': 'Chan Sung Jung'}, {'red': 'Aljamain Sterling', 'blue': 'Petr Yan'}]}
        self.assertTrue(posters.poster_matches_card('https://ufc.com/s3/2022-03/040922-ufc-273-volk-vs-tkz.jpg', card))
        self.assertTrue(posters.poster_matches_card('https://ufc.com/s3/2022-03/x-ufc-273-sterling-vs-yan-2-sg-hero.jpg', card))
        self.assertFalse(posters.poster_matches_card('https://ufc.com/s3/2022-03/x-ufc-273-holloway-vs-ortega-sg-hero.jpg', card))


    def test_art_without_marker_needs_the_card_number_or_both_headliners(self):
        card = {'number': 277, 'bouts': [{'red': 'Julianna Peña', 'blue': 'Amanda Nunes'}]}
        fn = {'number': None, 'bouts': [{'red': 'Arman Tsarukyan', 'blue': 'Mateusz Gamrot'}]}
        self.assertTrue(posters.named_for_card('https://ufc.com/s3/2022-07/ufc-277_0.jpg', card))
        self.assertFalse(posters.named_for_card('https://ufc.com/s3/2022-07/ufc-2770.jpg', card))
        self.assertTrue(posters.named_for_card('https://ufc.com/s3/2022-06/tsarukyan-gamrot.jpg', fn))
        self.assertFalse(posters.named_for_card('https://ufc.com/s3/2022-06/tsarukyan-octagon.jpg', fn))
        self.assertFalse(posters.named_for_card('https://ufc.com/s3/generic-background.jpg', fn))


if __name__ == '__main__':
    unittest.main()
