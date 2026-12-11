#!/usr/bin/env python3
"""Find full fights published on the official UFC YouTube channels and link them to CageInfo's past bouts.

Usage: YOUTUBE_API_KEY=… python3 scripts/sync-fight-videos.py [--dry-run]

- Reads each channel's uploads back to the oldest season CageInfo has (YouTube Data API v3, uploads playlist:
  1 quota unit per 50 videos, a few hundred units a day against a free limit of 10,000). A video can only be of a
  fight that happened before it was published, so older uploads could not match any known bout.
- Keeps only full fights («Free Fight», «Full Fight», «Pelea completa», «Luta completa», «Полный бой»…)
  and links a video to a bout only when the two names around «vs» are that bout's fighters (surname and, outside
  Cyrillic titles, any first name), the event took place before the video was published and the video lasts about
  as long as the fight. Rematches are told apart by the number after the names («… 2»), the event number or the date.
- Checks the saved videos every run and drops those that no longer play inside the site (not public, not
  embeddable, age-restricted) and notes the countries where YouTube blocks each one.
Writes assets/data/fight-videos.json. Without YOUTUBE_API_KEY it changes nothing.
"""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / 'assets/data/fight-videos.json'
API = 'https://www.googleapis.com/youtube/v3/'


def oldest_season(default='2023'):
    """January 1st of the oldest year CageInfo has fights of: archived seasons (scripts/import-history-year.py) and the
    older fights kept only for their videos (scripts/import-video-bouts.py)."""
    years = [default]
    try:
        years += list(json.loads((ROOT / 'assets/data/ufc-events-archive.json').read_text()).get('seasons', {}))
    except (OSError, ValueError):
        pass
    try:
        years += [str(y) for y in json.loads((ROOT / 'assets/data/video-bouts.json').read_text()).get('years', [])]
    except (OSError, ValueError):
        pass
    return f'{min(years)}-01-01'


SINCE = oldest_season()
# Official UFC channels (handle → language of the commentary).
# Eurosport España holds UFC broadcast rights in Spain. It publishes summaries, not full fights: from that channel the
# summary of each bout is linked (kind «summary»); the site shows it with its own «Ver resumen» button, after the full fight.
CHANNELS = {'@EurosportEspaña': 'es', '@ufc': 'en', '@UFCEspanol': 'es', '@ufcbr': 'pt', '@UFCEurasia': 'ru'}
SUMMARY_CHANNELS = {'@EurosportEspaña'}
SUMMARY = re.compile(r'\bresumen\b', re.I)
NOT_A_SUMMARY = re.compile(r'entrevista|previa|rueda de prensa|conferencia|pesaje|careo|cara a cara|mejores momentos de|todos los|top \d|análisis|analisis|reacci', re.I)
SUMMARY_DAYS = 14   # Summaries come out in the days after the event: that also tells rematches apart.

FULL_FIGHT = re.compile(r'free fight|full fight|pelea completa|pelea gratis|luta completa|luta gr[aá]tis|luta gratuita|combate completo|lucha completa|полный бой|бой полностью|бесплатный бой', re.I)
NOT_A_FIGHT = re.compile(r'highlight|preview|press|conference|interview|entrevista|weigh|pesaje|faceoff|face off|reacts|react|breakdown|embedded|countdown|every finish|best of|top \d|compilation|mejores|melhores|лучш|подборк|трейлер|trailer', re.I)
CYRILLIC = dict(zip('абвгдеёжзийклмнопрстуфхцчшщъыьэюя', ['a','b','v','g','d','e','e','zh','z','i','i','k','l','m','n','o','p','r','s','t','u','f','kh','ts','ch','sh','shch','','y','','e','yu','ya']))


def plain(text):
    """Lower-case Latin letters only: accents removed and Cyrillic transliterated."""
    text = re.sub(r"['’`´]", '', str(text).lower())   # O'Malley / O’Malley
    text = ''.join(CYRILLIC.get(ch, ch) for ch in text)
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', ' ', text).strip()


def bout_key(event_id, red, blue):
    return f"{event_id}|{'|'.join(sorted((plain(red), plain(blue))))}"


def load_bouts():
    """Every finished bout CageInfo knows: current season and archived seasons."""
    events = json.loads((ROOT / 'assets/data/ufc-events.json').read_text())['events']
    try:
        archive = json.loads((ROOT / 'assets/data/ufc-events-archive.json').read_text())
        events += [e for season in archive.get('seasons', {}).values() for e in season.get('events', [])]
    except OSError:
        pass
    try:
        # Older fights (2018–2020) of the fighters on CageInfo, kept only for their videos (scripts/import-video-bouts.py).
        older = json.loads((ROOT / 'assets/data/video-bouts.json').read_text())
        events += [{**e, 'status': 'completed', 'bouts': [{**b, 'round': b.get('round'), 'time': b.get('time')} for b in e['bouts']]}
                   for e in older.get('events', [])]
    except (OSError, ValueError):
        pass
    bouts = []
    for event in events:
        if event.get('status') != 'completed':
            continue
        for bout in event.get('bouts', []):
            bouts.append({'event': event['id'], 'number': event.get('number'), 'date': event['date'], 'red': bout['red'], 'blue': bout['blue'],
                          'round': bout.get('round'), 'time': bout.get('time')})
    return bouts


def held_bouts():
    """Bouts of official cards already held whose results are not confirmed yet: Eurosport (a reliable source)
    can link its summaries to them at once."""
    now = datetime.now(timezone.utc)
    bouts = []
    for event in json.loads((ROOT / 'assets/data/ufc-events.json').read_text())['events']:
        if event.get('type') != 'official' or event.get('status') in ('completed', 'cancelled', 'postponed'):
            continue
        if datetime.fromisoformat(event['date'].replace('Z', '+00:00')) > now:
            continue
        bouts += [{'event': event['id'], 'number': event.get('number'), 'date': event['date'], 'red': b['red'], 'blue': b['blue'],
                   'round': b.get('round'), 'time': b.get('time')} for b in event.get('bouts', []) if b.get('red') and b.get('blue')]
    return bouts


SEPARATOR = re.compile(r'\s+(?:vs\.?|v\.?|x|против)\s+', re.I)
CUT_LEFT = re.compile(r'.*(?:[^\w\s\'’`´.\-]|\s-\s)')
CUT_RIGHT = re.compile(r'(?:[|:#(\[–—]|\s-\s).*')
SEQUEL = {'1': 1, '2': 2, '3': 3, '4': 4, '5': 5, 'ii': 2, 'iii': 3, 'iv': 4}
SUFFIXES = ('jr', 'junior', 'sr')


def sides(title):
    """The two names around «vs» (prefixes and suffixes removed) and the rematch number after the second, if any."""
    title = re.sub(r'#\s*([1-5])\b', r' \1 ', title)                         # «Vettori vs Dolidze #1»
    title = re.sub(r'#\w+', ' ', FULL_FIGHT.sub(' ', title))                # «#UFCVegas113 Pelea Completa Bautista»
    title = re.sub(r'["“”«»][^"“”«»]*["“”«»]|(?<!\w)[\'‘][^\'’]*[\'’](?!\w)', ' ', title)   # Nicknames: Marlon 'Chito' Vera
    parts = SEPARATOR.split(title, maxsplit=1)
    if len(parts) != 2:
        return None
    left = [w for w in plain(CUT_LEFT.sub('', parts[0])).split() if w not in SUFFIXES][-4:]
    right = [w for w in plain(CUT_RIGHT.sub('', parts[1])).split() if w not in SUFFIXES]
    sequel = None
    names = []
    for word in right:
        if word in SEQUEL:
            sequel = SEQUEL[word]
            break
        if word.isdigit():
            break
        names.append(word)
    names = names[:4]
    if not left or not names:
        return None
    return left, names, sequel


def distance(a, b):
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def is_fighter(side, name, cyrillic=False):
    """The side of the title names this fighter: same surname (last word), and any other word is part of the name.

    Transliterations differ (Махачев → makhachev, Эммет → emmet), so close spellings count; a different first name
    or a nickname (Бигфут Силва ≠ Karine Silva, Magomed Ankalaev ≠ Abus Magomedov) does not."""
    words = [w for w in plain(name).split() if w not in SUFFIXES]
    if not words:
        return False
    surname = words[-1]
    if not any(surname == last or (len(surname) >= 5 and distance(surname, last) <= (1 if len(surname) < 7 else 2))
               for last in {side[-1], side[-1].replace('dzh', 'j')}):
        return False
    if cyrillic:
        # First names transliterate too freely (Джеймс → dzheims, Майкл → maikl): the two surnames decide.
        return True
    return all(any(w == x or (len(w) >= 3 and distance(w, x) <= 3) for x in words[:-1] or words) for w in side[:-1])


def fight_seconds(bout):
    """Time the fight lasted (rounds of 5 minutes), or None when UFC did not publish it."""
    try:
        minutes, seconds = str(bout.get('time') or '').split(':')
        return (int(bout['round']) - 1) * 300 + int(minutes) * 60 + int(seconds), int(bout['round'])
    except (KeyError, ValueError, TypeError):
        return None


def fits(bout, duration, intro=None):
    """A full-fight video lasts about as long as the fight: the rounds, the breaks and a few minutes of introductions."""
    fought = fight_seconds(bout)
    if not duration or not fought:
        return True
    seconds, rounds = fought
    return seconds * 0.8 <= duration <= seconds + (rounds - 1) * 60 + (INTRO_SECONDS if intro is None else intro)


# Official uploads last the fight plus 1–4 minutes (up to ~11 with Russian commentary). The tighter margin is for
# rematches whose earlier meetings CageInfo does not know, where the length is the only proof.
INTRO_SECONDS = 12 * 60
STRICT_INTRO_SECONDS = 6 * 60


def pair(bout):
    return tuple(sorted((plain(bout['red']), plain(bout['blue']))))


def match(title, published, bouts, duration=None):
    """The bout a full-fight video shows, or None (see match_details)."""
    return match_details(title, published, bouts, duration)[0]


def match_details(title, published, bouts, duration=None):
    """The bout a full-fight video shows, or None when it is not a full fight or not unambiguous.

    duration (seconds) rules out a meeting whose length does not fit the video."""
    if not FULL_FIGHT.search(title) or NOT_A_FIGHT.search(title):
        return None, None
    parsed = sides(title)
    if not parsed:
        return None, None
    left, right, sequel = parsed
    ru = bool(re.search('[а-яё]', title.lower()))
    candidates = [b for b in bouts if b['date'] < published
                  and ((is_fighter(left, b['red'], ru) and is_fighter(right, b['blue'], ru))
                       or (is_fighter(left, b['blue'], ru) and is_fighter(right, b['red'], ru)))]
    if not candidates:
        return None, None
    if len({pair(b) for b in candidates}) > 1:
        return None, None
    if sequel:
        # «Pereira vs Ankalaev 2»: the second meeting, counting from the first CageInfo knows (its oldest season onwards). When the
        # number is higher than the meetings known, earlier ones are missing: only the latest can be the one, and
        # only when its length fits the video.
        meetings = sorted((b for b in bouts if pair(b) == pair(candidates[0])), key=lambda b: b['date'])
        if sequel <= len(meetings):
            chosen = meetings[sequel - 1]
            if chosen not in candidates:
                return None, None
            return (chosen, None) if fits(chosen, duration) else (None, None)
        candidates = [b for b in candidates if b is meetings[-1] and fight_seconds(b)]
        if not candidates or not duration or not fits(candidates[0], duration, STRICT_INTRO_SECONDS):
            return None, None
        return candidates[0], sequel    # A guess: checked against the other titles of the pair in settle_rematches.
    candidates = [b for b in candidates if fits(b, duration)]
    if not candidates:
        return None, None
    numbers = set(re.findall(r'ufc\s*(\d{3})', plain(title)))
    if numbers:
        numbered = [b for b in candidates if str(b['number']) in numbers]
        candidates = numbered or candidates
    # Rematch without a number: the most recent meeting before the video.
    candidates.sort(key=lambda b: b['date'], reverse=True)
    if len(candidates) > 1 and candidates[0]['date'][:10] == candidates[1]['date'][:10] and candidates[0]['event'] != candidates[1]['event']:
        return None, None
    return candidates[0], None


def match_summary(title, published, bouts, duration=None):
    """The bout a summary («X vs Y | RESUMEN EN ESPAÑOL Y HIGHLIGHTS») shows: both fighters, and the event in the
    two weeks before the video. Summaries last a few minutes."""
    if not SUMMARY.search(title) or FULL_FIGHT.search(title) or NOT_A_SUMMARY.search(title):
        return None
    if duration and not 45 <= duration <= 20 * 60:
        return None
    parsed = sides(title)
    if not parsed:
        return None
    left, right, _ = parsed
    try:
        limit = datetime.fromisoformat(published.replace('Z', '+00:00')).timestamp() - SUMMARY_DAYS * 86400
    except ValueError:
        return None
    candidates = [b for b in bouts if b['date'] < published and datetime.fromisoformat(b['date']).timestamp() >= limit
                  and ((is_fighter(left, b['red']) and is_fighter(right, b['blue'])) or (is_fighter(left, b['blue']) and is_fighter(right, b['red'])))]
    return candidates[0] if len(candidates) == 1 else None


def settle_rematches(guesses):
    """Rematch numbers above the meetings CageInfo knows (earlier ones were before its oldest season) only point to the latest known
    meeting when no title of the same pair gives that meeting a higher number: if «Holloway vs Poirier 3» is UFC 318,
    «Holloway vs Poirier 2» is an older fight. guesses: [(video id, bout, number)]. Returns the ids to drop."""
    highest = {}
    for _, bout, number in guesses:
        key = (bout['event'], pair(bout))
        highest[key] = max(highest.get(key, 0), number)
    return {video for video, bout, number in guesses if number < highest[(bout['event'], pair(bout))]}


def api(path, key, attempts=4, wait=5, **params):
    """One YouTube API call. Its passing errors (HTTP 5xx, timeouts) are retried a few times before giving up."""
    url = API + path + '?' + urlencode({**params, 'key': key})
    for attempt in range(1, attempts + 1):
        try:
            with urlopen(Request(url, headers={'Accept': 'application/json'}), timeout=30) as response:
                return json.load(response)
        except HTTPError as error:
            # Never print the URL: it carries the key.
            if error.code < 500 or attempt == attempts:
                raise RuntimeError(f'YouTube API {path}: HTTP {error.code}') from None
            print(f'::notice::YouTube API {path}: HTTP {error.code}; nuevo intento en {wait * attempt} s')
        except (TimeoutError, URLError) as error:
            if attempt == attempts:
                raise RuntimeError(f'YouTube API {path}: {type(error).__name__}') from None
            print(f'::notice::YouTube API {path}: {type(error).__name__}; nuevo intento en {wait * attempt} s')
        time.sleep(wait * attempt)


def channel(handle, key):
    data = api('channels', key, part='snippet,contentDetails', forHandle=handle)
    items = data.get('items') or []
    if not items:
        return None
    item = items[0]
    return {'id': item['id'], 'title': item['snippet']['title'], 'uploads': item['contentDetails']['relatedPlaylists']['uploads']}


def uploads(playlist, key, reach=None):
    """Uploads newest first, back to SINCE. reach (a dict) receives the oldest date read and whether YouTube's
    limit cut the list short."""
    token = None
    while True:
        params = {'part': 'snippet', 'playlistId': playlist, 'maxResults': 50}
        if token:
            params['pageToken'] = token
        page = api('playlistItems', key, **params)
        for item in page.get('items', []):
            snippet = item['snippet']
            video = snippet.get('resourceId', {}).get('videoId')
            published = snippet.get('publishedAt', '')
            if not video:
                continue
            if published[:10] < SINCE:
                return
            if reach is not None:
                reach['oldest'] = published
            yield {'id': video, 'title': snippet.get('title', ''), 'publishedAt': published}
        token = page.get('nextPageToken')
        if not token:
            # YouTube lists only the latest 20,000 uploads of a channel: when the list ends before SINCE, the older
            # ones are reached through searches (see backfill).
            if reach is not None and reach.get('oldest') and len_pages_full(page):
                reach['truncated'] = True
            return


def len_pages_full(page):
    """The last page of a list YouTube cut short is as full as the others (50 items); a channel's real first upload
    usually ends a shorter page."""
    return len(page.get('items', [])) >= 50 or page.get('pageInfo', {}).get('totalResults', 0) >= 20000


BACKFILL_QUERY = '"free fight"'   # One exact phrase: YouTube ranks OR searches loosely.


def months_between(start, end):
    """[(from, to)] month by month, from start (YYYY-MM-DD) up to end (an ISO date), as RFC 3339 times."""
    year, month = int(start[:4]), int(start[5:7])
    windows = []
    while f'{year:04d}-{month:02d}' <= end[:7]:
        nxt = (year + month // 12, month % 12 + 1)
        windows.append((f'{year:04d}-{month:02d}-01T00:00:00Z', f'{nxt[0]:04d}-{nxt[1]:02d}-01T00:00:00Z'))
        year, month = nxt
    return windows


def backfill(channel_id, oldest, key, pages=4):
    """Full fights a channel uploaded between SINCE and the oldest upload its list reached, found with YouTube's
    search month by month (100 quota units per page of 50 results)."""
    seen = set()
    for after, before in months_between(SINCE, oldest):
        token = None
        for _ in range(pages):
            params = {'part': 'snippet', 'channelId': channel_id, 'type': 'video', 'q': BACKFILL_QUERY, 'order': 'date',
                      'publishedAfter': after, 'publishedBefore': before, 'maxResults': 50}
            if token:
                params['pageToken'] = token
            page = api('search', key, **params)
            for item in page.get('items', []):
                video = item.get('id', {}).get('videoId')
                snippet = item.get('snippet', {})
                if video and video not in seen and snippet.get('publishedAt', '') < oldest:
                    seen.add(video)
                    yield {'id': video, 'title': html_text(snippet.get('title', '')), 'publishedAt': snippet.get('publishedAt', '')}
            token = page.get('nextPageToken')
            if not token:
                break


def html_text(text):
    """Search results escape the title (&amp;, &#39;…); the uploads list does not."""
    import html
    return html.unescape(text)


def details(ids, key, regions=None):
    """Length in seconds of the videos that play inside another page: public, embeddable, processed and not
    age-restricted (the others are left out). When given a dict,
    regions receives the countries where YouTube does not play each video: {'blocked': [...]} or {'allowed': [...]}."""
    found = {}
    ids = sorted(ids)
    for start in range(0, len(ids), 50):
        data = api('videos', key, part='status,contentDetails', id=','.join(ids[start:start + 50]), maxResults=50)
        for item in data.get('items', []):
            status, content = item.get('status', {}), item.get('contentDetails', {})
            # Age-restricted videos ask the visitor to sign in to YouTube and never play inside another page.
            age = content.get('contentRating', {}).get('ytRating') == 'ytAgeRestricted'
            processed = status.get('uploadStatus', 'processed') == 'processed'
            if status.get('privacyStatus') == 'public' and status.get('embeddable', True) and processed and not age:
                found[item['id']] = iso_seconds(item.get('contentDetails', {}).get('duration', ''))
                if regions is not None:
                    regions[item['id']] = region_rule(item.get('contentDetails', {}).get('regionRestriction'))
    return found


def region_rule(restriction):
    """YouTube's regionRestriction as saved in fight-videos.json: the countries it is blocked in, or the only ones it
    plays in (ISO 3166-1 alpha-2 codes, sorted). None when it plays everywhere."""
    restriction = restriction or {}
    for kind in ('allowed', 'blocked'):
        codes = restriction.get(kind)
        if isinstance(codes, list):
            codes = sorted({c for c in codes if isinstance(c, str) and re.fullmatch(r'[A-Z]{2}', c)})
            if kind == 'allowed' or codes:
                return {kind: codes}
    return None


def apply_regions(found, regions):
    """Writes each video's current country rule (or removes it): rights change, so every run refreshes it."""
    for videos in found.values():
        for video in videos:
            video.pop('blocked', None)
            video.pop('allowed', None)
            if regions.get(video['id']):
                video.update(regions[video['id']])
    return found


def iso_seconds(text):
    """PT1H2M3S → 3723 (None when YouTube gives no length)."""
    parts = re.fullmatch(r'P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', text or '')
    if not parts or not any(parts.groups()):
        return None
    d, h, mi, se = (int(x or 0) for x in parts.groups())
    return ((d * 24 + h) * 60 + mi) * 60 + se


def suggest_channels(name, key):
    """Diagnosis for a channel without full fights: other channels with that name (one search, 100 units)."""
    found = api('search', key, part='snippet', type='channel', q=name, maxResults=6).get('items', [])
    ids = [item['snippet']['channelId'] for item in found]
    if not ids:
        return
    data = api('channels', key, part='snippet,statistics', id=','.join(ids)).get('items', [])
    print(f'  Canales parecidos a «{name}»:')
    for item in data:
        print(f"    · {item['snippet'].get('customUrl', '?')} — {item['snippet']['title']} — "
              f"{item.get('statistics', {}).get('subscriberCount', '?')} suscriptores, {item.get('statistics', {}).get('videoCount', '?')} vídeos")


def read_state():
    try:
        return json.loads(TARGET.read_text())
    except (OSError, ValueError):
        return {'schemaVersion': 1, 'source': 'YouTube', 'channels': {}, 'videos': {}}


def main():
    key = os.environ.get('YOUTUBE_API_KEY', '').strip()
    if not key:
        print('::notice::YOUTUBE_API_KEY no está configurada: los vídeos de las peleas no se actualizan.')
        return 0
    state = read_state()
    bouts = load_bouts()
    summary_bouts = bouts + held_bouts()
    channels, found, scanned, possible, guesses, truncated = {}, {}, 0, [], [], {}
    for handle, language in CHANNELS.items():
        info = channel(handle, key)
        if not info:
            print(f'::warning::No se encontró el canal {handle}')
            continue
        channels[handle] = {'id': info['id'], 'title': info['title'], 'language': language}
        print(f"Canal {handle}: {info['title']}")
        full = 0
        samples = []
        start = scanned
        reach = {}
        summaries = handle in SUMMARY_CHANNELS

        def candidate(video):
            return (summaries and SUMMARY.search(video['title']) and sides(video['title'])) or \
                (not summaries and FULL_FIGHT.search(video['title']) and not NOT_A_FIGHT.search(video['title']) and sides(video['title']))
        for video in uploads(info['uploads'], key, reach):
            scanned += 1
            if candidate(video):
                possible.append((video, language, handle))
                full += 1
            elif re.search(r'ufc|mma', video['title'], re.I) and len(samples) < 15:
                samples.append(video['title'])
        print(f"  {scanned - start} vídeos desde {SINCE}; {full} posibles {'resúmenes' if summaries else 'peleas completas'} en {handle}")
        if reach.get('truncated'):
            truncated[handle] = reach['oldest']
            print(f"  YouTube solo lista los últimos 20.000 vídeos de {handle}: llega hasta {reach['oldest'][:10]}")
            # The older stretch is searched once a week (or with --backfill); its videos are kept in between.
            if not summaries and ('--backfill' in sys.argv or datetime.now(timezone.utc).weekday() == 0):
                listed = list(backfill(info['id'], reach['oldest'], key))
                extra = [v for v in listed if candidate(v)]
                if '--dry-run' in sys.argv:
                    for v in listed[:12]:
                        print(f"    · {v['publishedAt'][:10]} {v['title']}")
                known = {v['id'] for v, _, _ in possible}
                extra = [v for v in extra if v['id'] not in known]
                possible.extend((v, language, handle) for v in extra)
                print(f"  Búsqueda en {handle} hasta {reach['oldest'][:10]}: {len(listed)} vídeos; {len(extra)} posibles peleas completas más antiguas")
        if '--dry-run' in sys.argv and not full:
            suggest_channels(info['title'], key)
        if '--dry-run' in sys.argv and samples:
            print('  Otros títulos de UFC/MMA (no reconocidos como pelea completa):')
            for title in samples:
                print(f'    · {title}')
    if not channels:
        print('::error::No se pudo leer ningún canal; se conservan los vídeos guardados.')
        return 1
    # Videos found before on a channel that could not be read today are kept (and checked again below).
    # So are those older than what a cut-short channel list reached (the weekly search finds them again).
    searched = {v['id'] for v, _, _ in possible}
    saved = [(video, bout) for bout, videos in state.get('videos', {}).items() for video in videos
             if video['channel'] not in channels or (video['channel'] in truncated and video['publishedAt'] < truncated[video['channel']]
                                                     and video['id'] not in searched)]
    regions = {}
    lengths = details({video['id'] for video, _, _ in possible} | {video['id'] for video, _ in saved}, key, regions)
    for video, language, handle in possible:
        if video['id'] not in lengths:
            continue
        if handle in SUMMARY_CHANNELS:
            bout, guessed = match_summary(video['title'], video['publishedAt'], summary_bouts, lengths[video['id']]), None
        else:
            bout, guessed = match_details(video['title'], video['publishedAt'], bouts, lengths[video['id']])
        if guessed:
            guesses.append((video['id'], bout, guessed))
        if not bout and handle in SUMMARY_CHANNELS:
            if '--dry-run' in sys.argv and re.search(r'ufc|mma', video['title'], re.I):   # Not tennis or cycling.
                print(f"  · Resumen sin combate reconocido: {video['title']} ({(lengths[video['id']] or 0) // 60} min)")
            continue
        if not bout:
            rough = match(video['title'], video['publishedAt'], bouts)
            if rough and fight_seconds(rough):
                fought = fight_seconds(rough)[0]
                print(f"  · Descartado por duración: {video['title']} ({(lengths[video['id']] or 0) // 60} min; "
                      f"{rough['event']} duró {fought // 60}:{fought % 60:02d})")
            continue
        entry = {'id': video['id'], 'language': language, 'channel': handle, 'title': video['title'], 'publishedAt': video['publishedAt']}
        if handle in SUMMARY_CHANNELS:
            entry['kind'] = 'summary'
        videos = found.setdefault(bout_key(bout['event'], bout['red'], bout['blue']), [])
        if not any(v['id'] == entry['id'] for v in videos):
            videos.append(entry)
    dropped = settle_rematches(guesses)
    for video_id in dropped:
        print(f'  · Descartado: número de revancha anterior a {SINCE[:4]} ({video_id})')
    found = {bout: [v for v in videos if v['id'] not in dropped] for bout, videos in found.items()}
    found = {bout: videos for bout, videos in found.items() if videos}
    for video, bout in saved:
        if video['id'] in lengths and not any(v['id'] == video['id'] for v in found.get(bout, [])):
            found.setdefault(bout, []).append(video)
    found = {bout: sorted(videos, key=lambda v: v['publishedAt']) for bout, videos in found.items()}
    apply_regions(found, regions)
    limited = [v for videos in found.values() for v in videos if 'blocked' in v or 'allowed' in v]
    in_spain = [v for v in limited if 'ES' in v.get('blocked', []) or ('allowed' in v and 'ES' not in v['allowed'])]
    print(f'{len(limited)} vídeos con restricción por países; {len(in_spain)} no se ven en España')
    before = {v['id'] for videos in state.get('videos', {}).values() for v in videos}
    after = {v['id'] for videos in found.values() for v in videos}
    print(f'{scanned} vídeos revisados; {len(found)} combates con vídeo ({len(after - before)} vídeos nuevos, {len(before - after)} retirados)')
    for bout, videos in sorted(found.items()):
        for video in videos:
            if video['id'] not in before:
                minutes = (lengths.get(video['id']) or 0) // 60
                print(f"  + {bout} ← [{video['language']}] {video['title']} ({minutes} min)")
    if found == state.get('videos') and channels == state.get('channels'):
        print('Sin cambios.')
        return 0
    if '--dry-run' not in sys.argv:
        payload = {'schemaVersion': 1, 'source': 'YouTube', 'synchronizedAt': datetime.now(timezone.utc).isoformat(), 'channels': channels, 'videos': found}
        TARGET.write_text(json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
