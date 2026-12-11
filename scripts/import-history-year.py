#!/usr/bin/env python3
"""Add a past season to CageInfo: its results to the permanent fight history and its cards to the archive.

Usage: python3 scripts/import-history-year.py 2025 [--dry-run]

Reads each official event page on UFC.com (the same source and parser as the daily results check)
and merges every completed bout (main card, prelims and early prelims) into
assets/data/fight-history.json, and the full cards (venue, sections, divisions, times, poster) into
assets/data/ufc-events-archive.json for the Carteleras season selector. It never touches the current
season's events feed and never removes saved bouts. Events are found without a listing page: numbered cards are tried by number
and Fight Nights by their dated address (ufc-fight-night-<month>-<day>-<year>); addresses that do
not exist are skipped. Nothing is written unless the season looks complete.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import importlib.util
import json
import re
from pathlib import Path
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / 'assets/data/fight-history.json'
ARCHIVE = ROOT / 'assets/data/ufc-events-archive.json'
POSTERS = ROOT / 'assets/images/events'
UFC = 'https://www.ufc.com/event/'
MONTHS = ('january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december')
spec = importlib.util.spec_from_file_location('official_card', ROOT / 'scripts/import-fight-nights.py')
html = importlib.util.module_from_spec(spec)
spec.loader.exec_module(html)
poster_spec = importlib.util.spec_from_file_location('event_poster', ROOT / 'scripts/sync-ufc-events.py')
posters = importlib.util.module_from_spec(poster_spec)
poster_spec.loader.exec_module(posters)


# Numbered cards that may fall in each season (a little wider than the real span: the date check drops the others).
NUMBERED = {2015: range(181, 196), 2016: range(194, 209), 2017: range(207, 222), 2018: range(219, 234),
            2019: range(232, 247), 2020: range(245, 258), 2021: range(255, 271), 2022: range(268, 284),
            2023: range(282, 298), 2024: range(296, 312), 2025: range(310, 325)}
UNPUBLISHED = 'Resultado no publicado por UFC'
NO_CONTEST = re.compile(r'could not continue|overturned|no contest', re.I)
NOTES = []   # Why numbered cards were skipped, printed at the end (they should all exist).


def fetch(slug):
    """The event page, or None when UFC.com has no such event (404 or a redirect away from events)."""
    url = UFC + slug
    try:
        with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=25) as response:
            final = response.geturl().rstrip('/')
            # Special numbered cards (e.g. «Noche UFC») can move to another event address: follow it.
            if final != url and not (slug[4:].isdigit() and final.startswith(UFC)):
                if slug[4:].isdigit():
                    NOTES.append(f'{slug}: UFC.com redirige a {final}')
                return None
            if final != url:
                NOTES.append(f'{slug}: leído desde {final}')
            data = response.read(3_000_001)
    except HTTPError as error:
        if error.code in (403, 404, 410):
            if slug[4:].isdigit():
                NOTES.append(f'{slug}: UFC.com responde {error.code}')
            return None
        raise
    if len(data) > 3_000_000:
        raise ValueError('Official page too large')
    return data.decode('utf-8')


def candidates(year, numbers):
    slugs = [f'ufc-{n}' for n in numbers]
    day = date(year, 1, 1)
    while day.year == year:
        slugs.append(f'ufc-fight-night-{MONTHS[day.month - 1]}-{day.day:02d}-{year}')
        day += timedelta(days=1)
    return slugs


def parse_event(page, slug, year, lenient=False, live=False):
    """Completed bouts of one official card, or None if it is not a finished card of that year. lenient (only for
    the older fights kept for their videos): fights outside the card sections, which some 2020 pages lack, and a bout
    listed twice merged into one instead of refusing the page. live (only for the results during the event,
    live_results.py): the card may not have started its main card yet."""
    parser = html.Parser()
    parser.feed(page)
    root = parser.root
    times = root.find('c-event-fight-card-broadcaster__time') + root.find('c-hero__headline-suffix')
    stamp = next((n.attrs.get('data-timestamp') for n in times if n.attrs.get('data-timestamp')), None)
    if not stamp:
        if slug[4:].isdigit():
            NOTES.append(f'{slug}: la página no indica la fecha del evento')
        return None
    start = datetime.fromtimestamp(int(stamp), timezone.utc)
    if start.year != year or (start > datetime.now(timezone.utc) and not live):
        return None
    number = slug[4:] if slug[4:].isdigit() else None
    bouts, card_bouts, incomplete = [], [], 0
    groups = [(section, [fight for card in root.find(id=card_id) for fight in card.find('c-listing-fight')])
              for card_id, section in (('main-card', 'main'), ('prelims-card', 'prelims'), ('early-prelims', 'early-prelims'))]
    if lenient and not any(fights for _, fights in groups):
        groups = [('main', root.find('c-listing-fight'))]
    for section, fights in groups:
        for fight in fights:
            red = html.first(fight, 'c-listing-fight__corner-name--red')
            blue = html.first(fight, 'c-listing-fight__corner-name--blue')
            corners = [fight.find('c-listing-fight__corner--' + c) for c in ('red', 'blue')]
            wins = [bool(c and c[0].find('c-listing-fight__outcome--win')) for c in corners]
            draw = bool(fight.find('c-listing-fight__outcome--draw'))
            no_contest = bool(fight.find('c-listing-fight__outcome--nc'))
            # UFC.com marks no winner in no contests; the method says it («Could Not Continue» after an
            # accidental foul, «Overturned» when a result was later changed to a no contest).
            if not (any(wins) or draw or no_contest) and NO_CONTEST.search(html.first(fight, 'method') or ''):
                no_contest = True
            if not red or not blue or red == blue or sum(wins) > 1 or not (any(wins) or draw or no_contest):
                incomplete += 1
                # What the page shows for this bout, to adapt the reader if UFC marks it another way.
                marks = sorted({c for node in [fight, *fight.find('c-listing-fight__outcome')] for c in node.attrs.get('class', '').split() if 'outcome' in c or 'result' in c})
                texts = [n.text() for n in fight.find('c-listing-fight__outcome')] + [html.first(fight, k) for k in ('method', 'round', 'time')]
                NOTES.append(f'{slug}: sin resultado completo: {red} vs {blue} · marcas {marks} · textos {texts}')
                # The bout stays on the card (it may be the headliner), without a result: never guessed.
                if red and blue and red != blue:
                    card_bouts.append({'red': red, 'blue': blue, 'section': section, 'division': html.first(fight, 'c-listing-fight__class-text'),
                                       'winner': None, 'outcome': UNPUBLISHED, 'method': '', 'round': '', 'time': ''})
                continue
            result = 'red' if wins[0] else 'blue' if wins[1] else 'draw' if draw else 'nc'
            method, round_, time = (html.first(fight, k) for k in ('method', 'round', 'time'))
            bouts.append({'date': start.isoformat(), 'event': slug, 'title': f'UFC {number}' if number else 'UFC Fight Night',
                          'red': red, 'blue': blue, 'result': result, 'method': method or None, 'round': round_ or None})
            # The same bout in the shape of the events feed, for the season archive.
            card_bouts.append({'red': red, 'blue': blue, 'section': section, 'division': html.first(fight, 'c-listing-fight__class-text'),
                         'winner': red if result == 'red' else blue if result == 'blue' else None,
                         'outcome': 'Empate' if result == 'draw' else 'Sin resultado (No contest)' if result == 'nc' else None,
                         'method': method, 'round': round_, 'time': time})
    if len({frozenset((b['red'], b['blue'])) for b in bouts}) != len(bouts):
        if not lenient:
            raise ValueError(f'{slug}: duplicate bouts')
        unique = lambda items: list({frozenset((b['red'], b['blue'])): b for b in reversed(items)}.values())[::-1]
        bouts, card_bouts = unique(bouts), unique(card_bouts)
    event = None
    if card_bouts:
        event = {'id': slug, 'number': int(number) if number else None, 'eventKind': 'numbered' if number else 'fight-night',
                 'title': f'UFC {number}' if number else 'UFC Fight Night',
                 'subtitle': f"{card_bouts[0]['red']} vs {card_bouts[0]['blue']}",
                 'status': 'completed', 'date': start.isoformat(),
                 'location': html.first(root, 'field--name-venue') or 'Recinto no indicado', 'type': 'official',
                 'source': UFC + slug, 'checkedAt': datetime.now(timezone.utc).date().isoformat(),
                 'bouts': card_bouts, 'poster': None, 'posterAlt': None}
    return {'slug': slug, 'date': start.isoformat(), 'bouts': bouts, 'incomplete': incomplete, 'event': event, 'page': page}


def import_year(year, numbers, read=fetch, workers=4):
    events, missing = [], 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for slug, page in zip(candidates(year, numbers), pool.map(lambda s: (read(s)), candidates(year, numbers))):
            if page is None:
                missing += 1
                continue
            event = parse_event(page, slug, year)
            if event:
                events.append(event)
    return sorted(events, key=lambda e: e['date']), missing


def check_season(events, year):
    """A season has dozens of cards with full results; refuse anything that looks partial."""
    bouts = sum(len(e['bouts']) for e in events)
    problems = [f"{e['slug']}: solo {len(e['bouts'])} combates con resultado" for e in events if len(e['bouts']) < 5]
    if not 30 <= len(events) <= 60:
        problems.append(f'{len(events)} veladas encontradas en {year} (se esperan 30-60)')
    if bouts < 350:
        problems.append(f'{bouts} combates con resultado (se esperan 350 o más)')
    return problems


def merge(history, events):
    key = lambda b: f"{b['event']}|{b['red']}|{b['blue']}"
    saved = {key(b): b for b in history['bouts']}
    added = 0
    for event in events:
        for bout in event['bouts']:
            if key(bout) not in saved:
                added += 1
            saved.setdefault(key(bout), bout)   # Never overwrite a result already saved from the live feed.
    bouts = sorted(saved.values(), key=lambda b: (b['date'], key(b)), reverse=True)
    return {**history, 'bouts': bouts}, added


def write(history):
    HISTORY.write_text('{"schemaVersion":1,"source":"UFC","bouts":[\n' + ',\n'.join(json.dumps(b, ensure_ascii=False, separators=(',', ':')) for b in history['bouts']) + '\n]}\n')


def archive_posters(cards, events, dry_run=False):
    """Official event art, saved like the current season's posters. A missing poster never blocks the import."""
    pages = {e['slug']: e['page'] for e in events}
    previous = {e['id']: e for season in read_archive().get('seasons', {}).values() for e in season.get('events', [])}
    saved = 0
    for card in cards:
        prior = previous.get(card['id'], {})
        card.update(poster=prior.get('poster'), posterAlt=prior.get('posterAlt'), posterSource=prior.get('posterSource'))
        try:
            posters.save_event_poster(card, pages[card['id']], POSTERS, read_public=(lambda url, size: b'\xff\xd8\xff') if dry_run else posters.public_bytes)
        except Exception as error:  # Optional image: keep the card.
            print(f"::warning::Sin póster para {card['id']}: {type(error).__name__}")
        saved += bool(card.get('poster'))
        if not card.get('poster') and '--dry-run' in sys.argv:
            # What the page header shows instead, to adapt the reader to older pages.
            hero = re.search(r'class="[^"]*c-hero[^"]*".{0,4000}', pages[card['id']], re.S)
            images = re.findall(r'(?:src|srcset|data-src)="([^"]+)"', hero.group(0)) if hero else []
            print(f"  · Sin póster {card['id']}: {images[:3] or 'ninguna imagen en la cabecera'}")
    return saved


def read_archive():
    try:
        return json.loads(ARCHIVE.read_text())
    except (OSError, ValueError):
        return {'schemaVersion': 1, 'source': 'UFC', 'seasons': {}}


def write_archive(year, cards):
    archive = read_archive()
    archive.setdefault('seasons', {})[str(year)] = {'events': sorted(cards, key=lambda e: e['date'], reverse=True)}
    archive['seasons'] = dict(sorted(archive['seasons'].items(), reverse=True))
    ARCHIVE.write_text(json.dumps(archive, ensure_ascii=False, indent=1) + '\n')


def main():
    year = int(sys.argv[1])
    # Numbered cards of each season (the date check discards any that fall in another year).
    numbers = NUMBERED.get(year, range(0))
    events, missing = import_year(year, numbers)
    for event in events:
        print(f"{event['date'][:10]} {event['slug']}: {len(event['bouts'])} combates" + (f" ({event['incomplete']} sin resultado completo)" if event['incomplete'] else ''))
    print(f'{len(events)} veladas de {year}, {sum(len(e["bouts"]) for e in events)} combates; {missing} direcciones sin velada')
    for note in NOTES:
        print(f'::notice::{note}')
    found = {e['slug'] for e in events}
    for slug in (f'ufc-{n}' for n in numbers):
        if slug not in found and not any(note.startswith(slug + ':') for note in NOTES):
            print(f'::notice::{slug}: no es de {year} o no tiene combates con resultado')
    problems = check_season(events, year)
    for problem in problems:
        print(f'::error::{problem}')
    if problems:
        return 1
    history, added = merge(json.loads(HISTORY.read_text()), events)
    print(f'{added} combates nuevos en el historial')
    cards = [e['event'] for e in events if e['event']]
    if '--dry-run' not in sys.argv:
        write(history)
        saved = archive_posters(cards, events)
        write_archive(year, cards)
        print(f'{len(cards)} carteleras de {year} en el archivo ({saved} pósteres)')
    else:
        saved = archive_posters(cards, events, dry_run=True)
        print(f'{len(cards)} carteleras de {year} irían al archivo ({saved} con póster)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
