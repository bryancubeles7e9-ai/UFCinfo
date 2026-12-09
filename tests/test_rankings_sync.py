import importlib.util
from datetime import datetime, timezone
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('rankings_sync', Path(__file__).resolve().parents[1] / 'scripts/sync-ufc-rankings.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def fixture():
    groups = []
    for label in module.CATEGORIES:
        rows = ''.join(f'<tr><td class="views-field-weight-class-rank">{rank}</td><td class="views-field-title"><a>Athlete {rank}</a></td></tr>' for rank in range(1, 16))
        groups.append(f'<div class="view-grouping"><div class="view-grouping-header">{label}</div><table><caption><h5>Champion &amp; Name</h5></caption><tbody>{rows}</tbody></table></div>')
    return '<div class="view-athlete-rankings view-display-id-block_1">' + ''.join(groups) + '</div><div class="view-athlete-rankings view-display-id-block_2">META</div><p data-rankings-footer="media">Last updated: Tuesday, Sep. 29</p>'


class RankingsTests(unittest.TestCase):
    def parse(self, html):
        return module.parse_rankings(html, datetime(2026, 10, 5, tzinfo=timezone.utc))
    def test_official_section_champion_and_top_fifteen(self):
        feed = self.parse(fixture())
        self.assertEqual(len(feed['categories']), 13)
        self.assertEqual(feed['published'], 'Tuesday, Sep. 29')
        for c in feed['categories']:
            self.assertEqual(c['ranks'], list(range(1, 16)))
            self.assertEqual(c['champion'], None if c['id'].startswith('p4p-') else 'Champion & Name')
    def test_partial_or_meta_only_rejected(self):
        for html in (fixture().replace('>15</td>', '>16</td>'), fixture().replace('view-display-id-block_1', 'view-display-id-block_2'), fixture().replace('Lightweight', 'Unknown')):
            with self.assertRaises(ValueError):
                self.parse(html)
    def test_competition_tie_skips_next_position(self):
        feed = self.parse(fixture().replace('>4</td>', '>3</td>'))
        self.assertEqual(feed['categories'][-1]['ranks'][:5], [1, 2, 3, 3, 5])
    def test_methodology_is_not_a_publication_date(self):
        feed = self.parse(fixture().replace('Last updated: Tuesday, Sep. 29', 'How are rankings determined?'))
        self.assertIsNone(feed['published'])
    def test_missing_new_division_rejected(self):
        with self.assertRaises(ValueError):
            self.parse(fixture().replace("Women's Bantamweight", 'Unknown'))
    def test_tied_positions_preserved(self):
        html = fixture().replace('<tbody>', '<tbody><tr><td class="views-field-weight-class-rank">1</td><td class="views-field-title">Tied athlete</td></tr>')
        feed = self.parse(html)
        self.assertEqual(feed['categories'][0]['ranks'][:3], [1, 1, 2])

if __name__ == '__main__':
    unittest.main()


class RankingChangesTests(unittest.TestCase):
    now = datetime(2026, 12, 9, tzinfo=timezone.utc)

    def feed(self, champion, names, ranks=None, published='Tuesday, Dec. 08'):
        return {'published': published, 'categories': [{'id': 'bantamweight', 'champion': champion, 'names': names,
                                                         'ranks': ranks or list(range(1, len(names) + 1))}]}

    def test_moves_title_change_entries_and_exits(self):
        before = self.feed('Merab', ['Sean', 'Song', 'Umar', 'Cory'])
        after = self.feed('Petr', ['Merab', 'Umar', 'Sean', 'Nuevo'])
        result = module.with_changes(before, after, self.now)
        change = result['changes'][0]
        self.assertEqual(change['published'], 'Tuesday, Dec. 08')
        category = change['categories'][0]
        self.assertEqual(category['id'], 'bantamweight')
        self.assertEqual(category['moves'], [{'name': 'Merab', 'from': 0, 'to': 1}, {'name': 'Umar', 'from': 3, 'to': 2},
                                             {'name': 'Sean', 'from': 1, 'to': 3}])
        self.assertEqual(category['entered'], [{'name': 'Petr', 'to': 0}, {'name': 'Nuevo', 'to': 4}])
        self.assertEqual(category['left'], [{'name': 'Song', 'from': 2}, {'name': 'Cory', 'from': 4}])

    def test_same_positions_add_nothing_and_history_is_kept_and_capped(self):
        same = self.feed('Merab', ['Sean', 'Song'])
        self.assertEqual(module.with_changes(same, same, self.now)['changes'], [])
        old = [{'published': f'p{i}', 'detectedAt': '2026-01-01T00:00:00+00:00', 'categories': []} for i in range(20)]
        carried = module.with_changes({**same, 'changes': old}, self.feed('Merab', ['Song', 'Sean']), self.now)['changes']
        self.assertEqual(len(carried), module.KEEP_CHANGES)
        self.assertEqual(carried[0]['published'], 'Tuesday, Dec. 08')
        self.assertEqual(carried[1]['published'], 'p0')
        # Only the synchronization time changed: the history stays as it was.
        self.assertEqual(module.with_changes({**same, 'changes': old}, same, self.now)['changes'], old[:module.KEEP_CHANGES])

    def test_first_run_without_previous_file(self):
        self.assertEqual(module.with_changes(None, self.feed('Merab', ['Sean']), self.now)['changes'], [])
