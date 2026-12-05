"""Results while a card is being fought: only finished bouts, only cards in their event window, cached."""
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

import live_results


def fight(red, blue, winner=None):
    corner = lambda side, name: (f'<div class="c-listing-fight__corner--{side}">'
                                 + ('<div class="c-listing-fight__outcome--win">Win</div>' if winner == name else '') + '</div>')
    method = '<div class="method">KO/TKO</div><div class="round">2</div><div class="time">1:00</div>' if winner else ''
    return (f'<div class="c-listing-fight">{corner("red", red)}{corner("blue", blue)}'
            f'<div class="c-listing-fight__corner-name--red">{red}</div><div class="c-listing-fight__corner-name--blue">{blue}</div>{method}</div>')


START = datetime(2026, 12, 13, 2, tzinfo=timezone.utc)
PAGE = (f'<div class="c-hero__headline-suffix" data-timestamp="{int(START.timestamp())}"></div>'
        f'<div id="main-card">{fight("Charles Oliveira", "Diego Lopes")}</div>'
        f'<div id="prelims-card">{fight("Roque Conceicao", "Nilson Rojas", winner="Roque Conceicao")}</div>')


class LiveResultsTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.file = Path(self.dir.name) / 'events.json'
        self.file.write_text(json.dumps({'events': [
            {'id': 'ufc-335', 'type': 'official', 'status': 'scheduled', 'date': START.isoformat()},
            {'id': 'ufc-334', 'type': 'official', 'status': 'completed', 'date': '2026-11-14T03:00:00+00:00'}]}))
        self.reads = []

    def tearDown(self):
        self.dir.cleanup()

    def service(self, at, page=PAGE):
        def read(slug):
            self.reads.append(slug)
            if isinstance(page, Exception):
                raise page
            return page
        return live_results.LiveResults(self.file, read=read, clock=lambda: at.timestamp())

    def test_only_finished_bouts_while_the_card_is_on(self):
        payload = self.service(datetime(2026, 12, 13, 0, 30, tzinfo=timezone.utc)).results('ufc-335')
        self.assertEqual(payload['results'], [{'red': 'Roque Conceicao', 'blue': 'Nilson Rojas', 'winner': 'Roque Conceicao',
                                               'outcome': None, 'method': 'KO/TKO', 'round': '2', 'time': '1:00'}])

    def test_cards_outside_their_window_or_completed_are_not_read(self):
        early = self.service(datetime(2026, 12, 12, 10, tzinfo=timezone.utc))
        self.assertIsNone(early.results('ufc-335'))
        self.assertIsNone(early.results('ufc-334'))
        self.assertIsNone(early.results('ufc-999'))
        self.assertEqual(self.reads, [])

    def test_ufc_is_read_at_most_every_two_minutes_and_the_last_answer_survives_a_failure(self):
        now = [datetime(2026, 12, 13, 0, 30, tzinfo=timezone.utc).timestamp()]
        pages = [PAGE]
        service = live_results.LiveResults(self.file, read=lambda slug: self.reads.append(slug) or (pages[0] if not isinstance(pages[0], Exception) else (_ for _ in ()).throw(pages[0])),
                                           clock=lambda: now[0])
        first = service.results('ufc-335')
        service.results('ufc-335')
        self.assertEqual(len(self.reads), 1)
        now[0] += 121
        pages[0] = OSError('down')
        self.assertEqual(service.results('ufc-335'), first, 'Last good answer kept')
        self.assertEqual(len(self.reads), 2)

    def test_a_failure_without_earlier_answer_is_an_error(self):
        with self.assertRaises(OSError):
            self.service(datetime(2026, 12, 13, 0, 30, tzinfo=timezone.utc), page=OSError('down')).results('ufc-335')


if __name__ == '__main__':
    unittest.main()
