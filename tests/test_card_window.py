import importlib.util
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('card_window', ROOT / 'scripts/card_window.py')
card_window = importlib.util.module_from_spec(spec)
spec.loader.exec_module(card_window)

CARD = {
    'id': 'ufc-335', 'title': 'UFC 335', 'status': 'scheduled', 'date': '2026-12-13T02:00:00+00:00',
    'sectionSchedule': {'starts': {
        'main': '2026-12-13T02:00:00+00:00',
        'prelims': '2026-12-13T00:00:00+00:00',
        'early-prelims': '2026-12-12T22:00:00+00:00',
    }},
}


def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


class CardWindowTest(unittest.TestCase):
    def test_from_an_hour_before_the_first_bout_to_four_hours_after_the_main_card(self):
        self.assertIsNone(card_window.live_card([CARD], at('2026-12-12T20:59:00')))
        self.assertEqual(card_window.live_card([CARD], at('2026-12-12T21:00:00'))['id'], 'ufc-335')
        self.assertIsNotNone(card_window.live_card([CARD], at('2026-12-13T03:30:00')))
        self.assertIsNotNone(card_window.live_card([CARD], at('2026-12-13T06:00:00')))
        self.assertIsNone(card_window.live_card([CARD], at('2026-12-13T06:01:00')))

    def test_completed_cards_and_cards_without_times_never_block(self):
        self.assertIsNone(card_window.live_card([dict(CARD, status='completed')], at('2026-12-13T03:00:00')))
        self.assertIsNone(card_window.live_card([{'id': 'x', 'status': 'scheduled'}], at('2026-12-13T03:00:00')))

    def test_only_the_date_is_used_when_there_is_no_section_schedule(self):
        card = {'id': 'fn', 'status': 'scheduled', 'date': '2026-12-20T01:00:00Z'}
        self.assertIsNotNone(card_window.live_card([card], at('2026-12-20T00:00:00')))
        self.assertIsNone(card_window.live_card([card], at('2026-12-19T23:59:00')))

    def test_the_scheduled_data_workflows_wait_for_the_card(self):
        for name in ('ufc-events.yml', 'fight-videos.yml'):
            text = (ROOT / '.github/workflows' / name).read_text(encoding='utf-8')
            self.assertIn('scripts/card_window.py --github-output', text, name)
            self.assertIn('LIVE' if name == 'fight-videos.yml' else "live != 'true'", text, name)


if __name__ == '__main__':
    unittest.main()
