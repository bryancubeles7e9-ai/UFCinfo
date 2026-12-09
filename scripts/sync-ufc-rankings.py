"""Import official UFC media rankings, preserving the last valid feed on failure."""
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import tempfile
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SOURCE = 'https://www.ufc.com/rankings'
CATEGORIES = {
    "Men's Pound-for-Pound": 'p4p-men',
    "Women's Pound-for-Pound": 'p4p-women',
    'Flyweight': 'flyweight',
    'Bantamweight': 'bantamweight',
    'Featherweight': 'featherweight',
    'Lightweight': 'lightweight',
    'Welterweight': 'welterweight',
    'Middleweight': 'middleweight',
    'Light Heavyweight': 'light-heavyweight',
    'Heavyweight': 'heavyweight',
    "Women's Strawweight": 'strawweight-women',
    "Women's Flyweight": 'flyweight-women',
    "Women's Bantamweight": 'bantamweight-women',
}

class Node:
    def __init__(self, tag='', attrs=()):
        self.tag, self.attrs, self.children = tag, dict(attrs), []
    def text(self):
        return ' '.join(''.join(c.text() if isinstance(c, Node) else c for c in self.children).split())
    def find(self, predicate):
        found = [self] if predicate(self) else []
        for c in self.children:
            if isinstance(c, Node):
                found.extend(c.find(predicate))
        return found
    def has(self, cls):
        return cls in self.attrs.get('class', '').split()

class Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.stack = [self.root]
    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in ('area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'):
            self.stack.append(node)
    def handle_endtag(self, tag):
        for i in range(len(self.stack)-1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break
    def handle_data(self, data):
        self.stack[-1].children.append(data)


def parse_rankings(html, now):
    parser = Parser()
    parser.feed(html)
    views = parser.root.find(lambda n: n.has('view-athlete-rankings') and n.has('view-display-id-block_1'))
    if len(views) != 1:
        raise ValueError('Official All Rankings section missing or ambiguous')
    categories = []
    for group in views[0].find(lambda n: n.has('view-grouping')):
        headers = group.find(lambda n: n.has('view-grouping-header'))
        label = headers[0].text().replace(' Top Rank', '') if headers else ''
        if label not in CATEGORIES:
            continue
        leaders = group.find(lambda n: n.tag == 'h5')
        champion = leaders[0].text() if leaders else None
        rows = []
        for row in group.find(lambda n: n.tag == 'tr'):
            ranks = row.find(lambda n: n.has('views-field-weight-class-rank'))
            names = row.find(lambda n: n.has('views-field-title'))
            if not ranks or not names:
                raise ValueError('Incomplete ranking row')
            value = ranks[0].text()
            if not re.fullmatch(r'\d+', value):
                raise ValueError('Invalid ranking position')
            rank = int(value)
            if 1 <= rank <= 15:
                rows.append((rank, names[0].text()))
        if len(rows) < 15 or max((r for r, _ in rows), default=0) != 15 or any(r > i + 1 for i, (r, _) in enumerate(rows)) or len(rows) > 20 or any(not name for _, name in rows) or len({name for _, name in rows}) != len(rows):
            raise ValueError('Incomplete or duplicate top 15')
        if rows != sorted(rows, key=lambda row: row[0]):
            raise ValueError('Ranking positions out of order')
        p4p = CATEGORIES[label].startswith('p4p-')
        if not p4p and not champion:
            raise ValueError('Champion missing')
        categories.append({'id': CATEGORIES[label], 'champion': None if p4p else champion, 'names': [n for _, n in rows], 'ranks': [r for r, _ in rows]})
    if len(categories) != len(CATEGORIES) or {c['id'] for c in categories} != set(CATEGORIES.values()):
        raise ValueError('Required categories missing or duplicated')
    dates = parser.root.find(lambda n: n.attrs.get('data-rankings-footer') == 'media')
    published = next((n.text().split('Last updated:', 1)[1].strip() for n in dates if 'Last updated:' in n.text()), None)
    return {'schemaVersion': 1, 'source': SOURCE, 'synchronizedAt': now.isoformat(), 'published': published, 'categories': categories}


KEEP_CHANGES = 12   # Ranking updates kept in «Últimos cambios» (UFC publishes about one a week).


def positions(category):
    """Name → position; a divisional champion is position 0 («C» on the page)."""
    places = {name: rank for name, rank in zip(category.get('names', []), category.get('ranks', []))}
    if category.get('champion'):
        places[category['champion']] = 0
    return places


def category_changes(before, after):
    """Who moved, entered or left between two versions of one category (None when nothing changed)."""
    old, new = positions(before), positions(after)
    moves = [{'name': name, 'from': old[name], 'to': rank} for name, rank in new.items() if name in old and old[name] != rank]
    entered = [{'name': name, 'to': rank} for name, rank in new.items() if name not in old]
    left = [{'name': name, 'from': rank} for name, rank in old.items() if name not in new]
    if not (moves or entered or left):
        return None
    order = lambda item: (item.get('to', item.get('from')), item['name'])
    return {'moves': sorted(moves, key=order), 'entered': sorted(entered, key=order), 'left': sorted(left, key=order)}


def with_changes(previous, feed, now):
    """The new feed carrying the previous «changes», plus one more entry when any position changed."""
    history = [entry for entry in (previous or {}).get('changes', []) if isinstance(entry, dict)]
    before = {c['id']: c for c in (previous or {}).get('categories', []) if isinstance(c, dict) and c.get('id')}
    categories = []
    for category in feed['categories']:
        if category['id'] in before:
            change = category_changes(before[category['id']], category)
            if change:
                categories.append({'id': category['id'], **change})
    if categories:
        history.insert(0, {'published': feed.get('published'), 'detectedAt': now.isoformat(), 'categories': categories})
    return {**feed, 'changes': history[:KEEP_CHANGES]}


def main():
    try:
        request = Request(SOURCE, headers={'User-Agent': 'Mozilla/5.0 (compatible; Octagon/1.0)', 'Accept': 'text/html'})
        with urlopen(request, timeout=30) as response:
            html = response.read(3_000_001)
        if len(html) > 3_000_000:
            raise ValueError('Response too large')
        now = datetime.now(timezone.utc)
        feed = parse_rankings(html.decode('utf-8'), now)
        target = ROOT / 'assets/data/ufc-rankings.json'
        try:
            previous = json.loads(target.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            previous = None
        feed = with_changes(previous, feed, now)
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=target.parent, delete=False) as tmp:
            json.dump(feed, tmp, ensure_ascii=False, indent=2)
            tmp.write('\n')
        Path(tmp.name).replace(target)
        print(f'Updated {len(feed["categories"])} official UFC ranking categories')
    except Exception as error:
        print(f'Rankings unchanged: {error}', file=sys.stderr)
        return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())
