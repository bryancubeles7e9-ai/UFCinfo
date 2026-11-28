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


if __name__ == '__main__':
    unittest.main()
