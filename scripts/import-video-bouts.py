#!/usr/bin/env python3
"""Older fights (2018–2020) of the fighters on CageInfo, only so their full-fight videos can be found.

Usage: python3 scripts/import-video-bouts.py [--dry-run]

These seasons are not added to Carteleras or to the fight history: UFC.com does not publish complete results for
many of their bouts. A video only needs the two fighters and the date, so this keeps, for each official card of
those years, the bouts with at least one fighter from CageInfo's catalogue (with round and time when UFC.com has
them). scripts/sync-fight-videos.py matches videos against them, and each profile's «Vídeos» tab and Mi esquina
show them. Older cards have irregular addresses on UFC.com (ufc-fight-night-phoenix-2019,
ufc-fight-night-brooklyn-jan-19-2019…), so they are found through UFC.com's list of past events.
Writes assets/data/video-bouts.json. Nothing is written if the result looks incomplete.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / 'assets/data/video-bouts.json'
YEARS = (2018, 2019, 2020)
LISTING = 'https://www.ufc.com/events?page={}'
EVENT_LINK = re.compile(r'href="(?:https?://www\.ufc\.com)?/event/([a-z0-9-]+)[?#"]')
STAMP = re.compile(r'data-(?:main-card-)?timestamp="(\d{9,11})"')
spec = importlib.util.spec_from_file_location('history_year', ROOT / 'scripts/import-history-year.py')
history = importlib.util.module_from_spec(spec)
spec.loader.exec_module(history)


def read(url, limit=3_000_000):
    try:
        with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=25) as response:
            return response.read(limit).decode('utf-8', 'replace')
    except HTTPError as error:
        if error.code in (403, 404, 410):
            return None
        raise


def listing_slugs(read_page=lambda n: read(LISTING.format(n)), pages=200, log=print):
    """Event addresses in UFC.com's list of past events, newest first, down to the end of 2017."""
    slugs, empty = [], 0
    oldest = datetime(YEARS[0], 1, 1, tzinfo=timezone.utc).timestamp()
    for number in range(pages):
        page = read_page(number)
        found = [s for s in dict.fromkeys(EVENT_LINK.findall(page or '')) if s not in slugs]
        stamps = [int(s) for s in STAMP.findall(page or '')]
        if number < 3 or number % 10 == 0:
            log(f'  página {number}: {len(found)} veladas nuevas' + (f", la más antigua del {datetime.fromtimestamp(min(stamps), timezone.utc):%Y-%m-%d}" if stamps else '') +
                (f" ({found[0]} … {found[-1]})" if found else ''))
        slugs += found
        empty = 0 if found else empty + 1
        if empty >= 3 or (stamps and max(stamps) < oldest):
            break
    return slugs


def numbered(year):
    return [f'ufc-{n}' for n in history.NUMBERED.get(year, ())]


def candidates(slugs):
    """Addresses that may be cards of 2018–2020: numbered cards of those years and others not dated in another year."""
    keep = []
    for slug in dict.fromkeys(slugs + [s for y in YEARS for s in numbered(y)]):
        number = slug[4:] if slug.startswith('ufc-') and slug[4:].isdigit() else None
        if number:
            if any(slug in numbered(y) for y in YEARS):
                keep.append(slug)
            continue
        years = {int(y) for y in re.findall(r'(?<!\d)(20\d\d)(?!\d)', slug)}
        if not years or years & set(YEARS):
            keep.append(slug)
    return keep


def parse(page, slug):
    """The card (any of the years), or None."""
    for year in YEARS:
        try:
            event = history.parse_event(page, slug, year, lenient=True)
        except ValueError:
            return None
        if event and event.get('event'):
            return event['event']
    return None


def catalogue_matches(names):
    """For each name, whether it is a fighter of CageInfo's catalogue (the same lookup the site uses)."""
    output = subprocess.run(['node', '--input-type=module', '-e', """
      import { directoryFighterByName } from './assets/js/fighter-directory.js';
      const names = JSON.parse(await new Promise(r => { let s = ''; process.stdin.on('data', d => s += d).on('end', () => r(s)); }));
      console.log(JSON.stringify(names.map(n => Boolean(directoryFighterByName(n)))));
    """], cwd=ROOT, input=json.dumps(names), capture_output=True, text=True, check=True).stdout
    return dict(zip(names, json.loads(output)))


def known_events():
    """Cards already in CageInfo (current season and archive): their videos are found through them."""
    ids = {e['id'] for e in json.loads((ROOT / 'assets/data/ufc-events.json').read_text())['events']}
    archive = json.loads((ROOT / 'assets/data/ufc-events-archive.json').read_text())
    return ids | {e['id'] for s in archive.get('seasons', {}).values() for e in s.get('events', [])}


def build(cards, matches):
    events = []
    for card in sorted(cards, key=lambda c: c['date'], reverse=True):
        bouts = [{'red': b['red'], 'blue': b['blue'], **({'round': b['round'], 'time': b['time']} if b.get('round') and b.get('time') else {})}
                 for b in card['bouts'] if matches.get(b['red']) or matches.get(b['blue'])]
        if bouts:
            events.append({'id': card['id'], 'title': card['title'], **({'number': card['number']} if card.get('number') else {}),
                           'date': card['date'], 'bouts': bouts})
    return {'schemaVersion': 1, 'source': 'UFC', 'years': list(YEARS), 'events': events}


def check(cards):
    problems = []
    for year in YEARS:
        count = sum(1 for c in cards if c['date'][:4] == str(year))
        if count < 30:
            problems.append(f'{year}: {count} veladas encontradas (se esperan 30 o más)')
    return problems


def main():
    print('Lista de veladas pasadas en UFC.com:')
    slugs = listing_slugs()
    known = known_events()
    todo = [s for s in candidates(slugs) if s not in known]
    print(f'{len(slugs)} direcciones en la lista; {len(todo)} posibles veladas de {YEARS[0]}-{YEARS[-1]}')
    with ThreadPoolExecutor(max_workers=4) as pool:
        pages = list(pool.map(lambda s: read(history.UFC + s), todo))
    cards = [card for slug, page in zip(todo, pages) if page and (card := parse(page, slug))]
    if '--dry-run' in sys.argv:
        # Addresses that gave no card: to see why some events of those years are missing.
        for slug, page in zip(todo, pages):
            if page and not parse(page, slug):
                stamp = re.search(r'data-timestamp="(\d+)"', page)
                when = datetime.fromtimestamp(int(stamp.group(1)), timezone.utc).date() if stamp else 'sin fecha'
                print(f'  · Sin cartelera: {slug} ({when}; {len(page)} bytes)')
                if str(when)[:4] in {str(y) for y in YEARS}:
                    ids = sorted(set(re.findall(r'id="([a-z-]*(?:card|prelim)[a-z-]*)"', page)))
                    names = re.findall(r'c-listing-fight__corner-name[^>]*>(.{0,160})', page, re.S)[:2]
                    print(f'      secciones {ids}; c-listing-fight: {page.count("c-listing-fight")}; corner-name: {len(names)} {[re.sub(r"\s+", " ", n)[:120] for n in names]}')
                    try:
                        history.parse_event(page, slug, int(str(when)[:4]))
                    except ValueError as error:
                        print(f'      error: {error}')
            elif not page:
                print(f'  · Sin página: {slug}')
    for year in YEARS:
        year_cards = [c for c in cards if c['date'][:4] == str(year)]
        print(f'{year}: {len(year_cards)} veladas, {sum(len(c["bouts"]) for c in year_cards)} combates')
    names = sorted({n for c in cards for b in c['bouts'] for n in (b['red'], b['blue'])})
    data = build(cards, catalogue_matches(names))
    bouts = sum(len(e['bouts']) for e in data['events'])
    print(f'{bouts} combates con algún luchador de CageInfo en {len(data["events"])} veladas')
    problems = check(cards)
    for problem in problems:
        print(f'::error::{problem}')
    if problems:
        return 1
    if '--dry-run' in sys.argv:
        print('Prueba: no se guarda nada.')
        return 0
    TARGET.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f'Guardado {TARGET.relative_to(ROOT)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
