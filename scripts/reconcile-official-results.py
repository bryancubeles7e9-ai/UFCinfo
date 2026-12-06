"""Verify recent cards against UFC, independently of the paid provider.

Only complete, identity-checked official cards replace results. Failures preserve
all saved data and remain visible in verification metadata for the next run.

UFC.com fills in results with its own scripts, and the static HTML can take days to catch up (the 21 November
2026 card took three). When the static page is still incomplete, the same official page is opened in a headless
browser (Playwright, when installed) and read with the same checks.
"""
from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import re
import tempfile
import unicodedata
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('official_card', ROOT / 'scripts/import-fight-nights.py')
html = importlib.util.module_from_spec(spec)
spec.loader.exec_module(html)


def pair(bout):
    # Accents and punctuation vary between sources («José Souza» / «Jose Souza»): compare without them.
    clean = lambda name: re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().casefold())
    return frozenset(clean(bout[k]) for k in ('red', 'blue'))


def completed_card(page, event, now):
    parser = html.Parser()
    parser.feed(page)
    main = parser.root.find(id='main-card')
    if len(main) != 1:
        raise ValueError('Official main card missing or ambiguous')
    times = main[0].find('c-event-fight-card-broadcaster__time') + parser.root.find('c-hero__headline-suffix')
    stamp = next((n.attrs.get('data-timestamp') for n in times if n.attrs.get('data-timestamp')), None)
    if not stamp:
        raise ValueError('Official event timestamp missing')
    start = datetime.fromtimestamp(int(stamp), timezone.utc)
    prior_start = datetime.fromisoformat(event['date'].replace('Z', '+00:00'))
    if abs((start - prior_start).total_seconds()) > 12 * 3600 or start > now:
        raise ValueError('Official event date mismatch or future event')
    bouts, incomplete = [], []
    for card_id, section in [('main-card', 'main'), ('prelims-card', 'prelims'), ('early-prelims', 'early-prelims')]:
        cards = parser.root.find(id=card_id)
        if len(cards) > 1:
            raise ValueError('Ambiguous official section')
        for card in cards:
            for fight in card.find('c-listing-fight'):
                red = html.first(fight, 'c-listing-fight__corner-name--red')
                blue = html.first(fight, 'c-listing-fight__corner-name--blue')
                corners = [fight.find('c-listing-fight__corner--' + c) for c in ('red', 'blue')]
                wins = [bool(c and c[0].find('c-listing-fight__outcome--win')) for c in corners]
                outcome = 'Empate' if fight.find('c-listing-fight__outcome--draw') else 'Sin resultado (No contest)' if fight.find('c-listing-fight__outcome--nc') else None
                method, round_, time = (html.first(fight, k) for k in ('method', 'round', 'time'))
                if not red or not blue or red == blue or sum(wins) > 1 or (not any(wins) and not outcome) or not method or not round_ or not time:
                    # Name every incomplete bout and what it lacks, so a stuck card can be diagnosed from the log.
                    missing = [name for name, value in (('winner', any(wins) or outcome), ('method', method), ('round', round_), ('time', time)) if not value]
                    incomplete.append(f'{red or "?"} vs {blue or "?"} ({section}) missing {", ".join(missing) or "valid corners"}')
                    continue
                bouts.append(dict(red=red, blue=blue, section=section,
                                  division=html.first(fight, 'c-listing-fight__class-text'),
                                  winner=red if wins[0] else blue if wins[1] else None,
                                  outcome=outcome, method=method, round=round_, time=time))
    if incomplete:
        raise ValueError(f'Official results not complete yet ({len(incomplete)} of {len(bouts) + len(incomplete)} bouts): ' + '; '.join(incomplete))
    pairs = {pair(b) for b in bouts}
    if not bouts or len(bouts) > 30 or len(pairs) != len(bouts):
        raise ValueError('Invalid official bout count')
    previous = event.get('bouts', [])
    if len(bouts) < (len(previous) + 1) // 2:
        raise ValueError('Official card appears truncated; preserve saved bouts')
    if previous and not pairs.intersection(pair(b) for b in previous):
        raise ValueError('Official card identity mismatch')
    # Never erase a previously verified result because another source omits it.
    for saved in previous:
        if pair(saved) not in pairs and (saved.get('winner') or saved.get('outcome')):
            bouts.append(saved)
    bouts.sort(key=lambda b: {'main': 0, 'prelims': 1, 'early-prelims': 2}.get(b.get('section', 'main'), 0))
    if len(bouts) > 30:
        raise ValueError('Merged card exceeds limit')
    return bouts


def fetch(event):
    url = 'https://www.ufc.com/event/' + event['id']
    if event.get('source') != url:
        raise ValueError('Unexpected event source')
    with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=25) as r:
        data = r.read(3_000_001)
    if len(data) > 3_000_000:
        raise ValueError('Official card too large')
    return data.decode('utf-8')


def fetch_rendered(event, base='https://www.ufc.com/event/'):
    """The official page after UFC.com's own scripts have run, or None when no browser is installed."""
    url = base + event['id']
    if base == 'https://www.ufc.com/event/' and event.get('source') != url:
        raise ValueError('Unexpected event source')
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page()
            page.goto(url, wait_until='domcontentloaded', timeout=90_000)
            try:   # Results appear a few seconds after the page loads.
                page.wait_for_selector('.c-listing-fight__outcome--win, .c-listing-fight__outcome--draw, .c-listing-fight__outcome--nc', timeout=30_000)
            except Exception:
                pass
            page.wait_for_timeout(3000)
            content = page.content()
        finally:
            browser.close()
    if len(content) > 6_000_000:
        raise ValueError('Official card too large')
    return content


def reconcile(feed, fetch_page=fetch, now=None, render_page=None):
    now = now or datetime.now(timezone.utc)
    targets = [e for e in feed['events'] if e.get('status') not in ('cancelled', 'postponed') and now - timedelta(days=14) <= datetime.fromisoformat(e['date'].replace('Z', '+00:00')) <= now]
    failed, updated = [], []
    for event in sorted(targets, key=lambda e: e['date'], reverse=True)[:3]:
        try:
            try:
                bouts = completed_card(fetch_page(event), event, now)
            except ValueError as error:
                lagging = 'not complete yet' in str(error)
                rendered = render_page(event) if render_page and lagging else None
                if rendered is None and lagging and event.get('status') == 'completed':
                    # Already verified (in a browser): a static page still catching up is no news, not a failure.
                    print(f"Official results of {event['id']} kept: the static UFC page is still catching up")
                    continue
                if rendered is None:
                    raise
                bouts = completed_card(rendered, event, now)
                print(f"Official results for {event['id']} read from the UFC page in a browser (static HTML still incomplete)")
            removed = [b for b in event.get('bouts', []) if pair(b) not in {pair(current) for current in bouts}]
            if removed:
                event['cardChanges'] = (event.get('cardChanges', []) + [
                    {'kind': 'removed-from-card', 'checkedAt': now.isoformat(), 'source': 'UFC', 'bout': b}
                    for b in removed])[-100:]
            event.pop('pendingBoutRemovals', None)
            event.update(bouts=bouts, status='completed', checkedAt=now.date().isoformat(),
                         resultsSource=event['source'], resultsCheckedAt=now.isoformat())
            updated.append(event['id'])
            if any(not b.get('winner') and not b.get('outcome') for b in bouts):
                failed.append(event['id'])
                print(f"::warning::Some saved bouts remain unverified for {event['id']}")
        except Exception as error:
            failed.append(event['id'])
            print(f"::warning::Official results preserved for {event['id']}: {error}")
    feed['resultsVerification'] = {'checkedAt': now.isoformat(), 'verifiedIds': updated, 'failedIds': failed}
    return feed


def main():
    path = ROOT / 'assets/data/ufc-events.json'
    feed = reconcile(json.loads(path.read_text()), render_page=fetch_rendered)
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False) as f:
        json.dump(feed, f, ensure_ascii=False, indent=2)
        f.write('\n')
    Path(f.name).replace(path)
    print('Official results verification:', json.dumps(feed['resultsVerification']))


if __name__ == '__main__':
    main()
