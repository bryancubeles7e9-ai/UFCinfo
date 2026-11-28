#!/usr/bin/env python3
"""Find full fights published on the official UFC YouTube channels and link them to UFCinfo's past bouts.

Usage: YOUTUBE_API_KEY=… python3 scripts/sync-fight-videos.py [--dry-run]

- Reads each channel's uploads since 2023 (YouTube Data API v3, uploads playlist: 1 quota unit per
  50 videos, a few hundred units a day against a free limit of 10,000).
- Keeps only full fights («Free Fight», «Full Fight», «Pelea completa», «Luta completa», «Полный бой»…)
  and links a video to a bout only when both fighters are on that card and the event took place
  before the video was published. Rematches are told apart by the event number in the title or the date.
- Checks the saved videos every run and drops those that are no longer public or embeddable.
Writes assets/data/fight-videos.json. Without YOUTUBE_API_KEY it changes nothing.
"""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import unicodedata
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / 'assets/data/fight-videos.json'
API = 'https://www.googleapis.com/youtube/v3/'
SINCE = '2023-01-01'
# Official UFC channels (handle → language of the commentary).
CHANNELS = {'@ufc': 'en', '@UFCEspanol': 'es', '@UFCBrasil': 'pt', '@UFCEurasia': 'ru'}

FULL_FIGHT = re.compile(r'free fight|full fight|pelea completa|luta completa|combate completo|lucha completa|полный бой|бой полностью|бесплатный бой', re.I)
NOT_A_FIGHT = re.compile(r'highlight|preview|press|conference|interview|entrevista|weigh|pesaje|faceoff|face off|reacts|react|breakdown|embedded|countdown|every finish|best of|top \d|compilation|mejores|melhores|лучш|подборк|трейлер|trailer', re.I)
CYRILLIC = dict(zip('абвгдеёжзийклмнопрстуфхцчшщъыьэюя', ['a','b','v','g','d','e','e','zh','z','i','i','k','l','m','n','o','p','r','s','t','u','f','kh','ts','ch','sh','shch','','y','','e','yu','ya']))


def plain(text):
    """Lower-case Latin letters only: accents removed and Cyrillic transliterated."""
    text = re.sub(r"['’`´]", '', str(text).lower())   # O'Malley / O’Malley
    text = ''.join(CYRILLIC.get(ch, ch) for ch in text)
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', ' ', text).strip()


def name_parts(name):
    """Words that identify a fighter in a title: the surname (and the last two words for compound names)."""
    words = [w for w in plain(name).split() if w not in ('jr', 'junior', 'sr', 'ii', 'iii')]
    return words[-1:] if words else []


def similar(word, text_words):
    """Exact word, or a close spelling (transliterations differ: Махачев → makhachev / mahachev)."""
    if word in text_words:
        return True
    if len(word) < 5:
        return False
    def distance(a, b):
        if abs(len(a) - len(b)) > 2:
            return 3
        previous = list(range(len(b) + 1))
        for i, ca in enumerate(a, 1):
            current = [i]
            for j, cb in enumerate(b, 1):
                current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
            previous = current
        return previous[-1]
    return any(distance(word, w) <= (1 if len(word) < 7 else 2) for w in text_words if len(w) >= 4)


def bout_key(event_id, red, blue):
    return f"{event_id}|{'|'.join(sorted((plain(red), plain(blue))))}"


def load_bouts():
    """Every finished bout UFCinfo knows: current season and archived seasons."""
    events = json.loads((ROOT / 'assets/data/ufc-events.json').read_text())['events']
    try:
        archive = json.loads((ROOT / 'assets/data/ufc-events-archive.json').read_text())
        events += [e for season in archive.get('seasons', {}).values() for e in season.get('events', [])]
    except OSError:
        pass
    bouts = []
    for event in events:
        if event.get('status') != 'completed':
            continue
        for bout in event.get('bouts', []):
            bouts.append({'event': event['id'], 'number': event.get('number'), 'date': event['date'], 'red': bout['red'], 'blue': bout['blue']})
    return bouts


def match(title, published, bouts):
    """The bout a full-fight video shows, or None when it is not a full fight or not unambiguous."""
    if not FULL_FIGHT.search(title) or NOT_A_FIGHT.search(title):
        return None
    words = set(plain(title).split())
    numbers = set(re.findall(r'ufc\s*(\d{3})', plain(title)))
    candidates = [b for b in bouts if b['date'] < published
                  and all(any(similar(part, words) for part in name_parts(name)) for name in (b['red'], b['blue']))]
    if not candidates:
        return None
    if numbers:
        numbered = [b for b in candidates if str(b['number']) in numbers]
        candidates = numbered or candidates
    # Rematch without event number: the most recent meeting before the video.
    candidates.sort(key=lambda b: b['date'], reverse=True)
    if len(candidates) > 1 and candidates[0]['date'][:10] == candidates[1]['date'][:10] and candidates[0]['event'] != candidates[1]['event']:
        return None
    return candidates[0]


def api(path, key, **params):
    url = API + path + '?' + urlencode({**params, 'key': key})
    try:
        with urlopen(Request(url, headers={'Accept': 'application/json'}), timeout=30) as response:
            return json.load(response)
    except HTTPError as error:
        # Never print the URL: it carries the key.
        raise RuntimeError(f'YouTube API {path}: HTTP {error.code}') from None


def channel(handle, key):
    data = api('channels', key, part='snippet,contentDetails', forHandle=handle)
    items = data.get('items') or []
    if not items:
        return None
    item = items[0]
    return {'id': item['id'], 'title': item['snippet']['title'], 'uploads': item['contentDetails']['relatedPlaylists']['uploads']}


def uploads(playlist, key):
    """Uploads newest first, back to SINCE."""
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
            yield {'id': video, 'title': snippet.get('title', ''), 'publishedAt': published}
        token = page.get('nextPageToken')
        if not token:
            return


def still_available(ids, key):
    """Saved videos that are still public and embeddable."""
    alive = set()
    ids = sorted(ids)
    for start in range(0, len(ids), 50):
        data = api('videos', key, part='status', id=','.join(ids[start:start + 50]), maxResults=50)
        for item in data.get('items', []):
            status = item.get('status', {})
            if status.get('privacyStatus') == 'public' and status.get('embeddable', True):
                alive.add(item['id'])
    return alive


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
    channels, found, scanned = {}, {}, 0
    for handle, language in CHANNELS.items():
        info = channel(handle, key)
        if not info:
            print(f'::warning::No se encontró el canal {handle}')
            continue
        channels[handle] = {'id': info['id'], 'title': info['title'], 'language': language}
        print(f"Canal {handle}: {info['title']}")
        for video in uploads(info['uploads'], key):
            scanned += 1
            bout = match(video['title'], video['publishedAt'], bouts)
            if not bout:
                continue
            entry = {'id': video['id'], 'language': language, 'channel': handle, 'title': video['title'], 'publishedAt': video['publishedAt']}
            videos = found.setdefault(bout_key(bout['event'], bout['red'], bout['blue']), [])
            if not any(v['id'] == entry['id'] for v in videos):
                videos.append(entry)
    if not channels:
        print('::error::No se pudo leer ningún canal; se conservan los vídeos guardados.')
        return 1
    # Videos found before on a channel that could not be read today are kept.
    for bout, videos in state.get('videos', {}).items():
        for video in videos:
            if video['channel'] not in channels and not any(v['id'] == video['id'] for v in found.get(bout, [])):
                found.setdefault(bout, []).append(video)
    alive = still_available({v['id'] for videos in found.values() for v in videos}, key) if found else set()
    found = {bout: sorted([v for v in videos if v['id'] in alive], key=lambda v: v['publishedAt']) for bout, videos in found.items()}
    found = {bout: videos for bout, videos in found.items() if videos}
    before = {v['id'] for videos in state.get('videos', {}).values() for v in videos}
    after = {v['id'] for videos in found.values() for v in videos}
    print(f'{scanned} vídeos revisados; {len(found)} combates con vídeo ({len(after - before)} vídeos nuevos, {len(before - after)} retirados)')
    for bout, videos in sorted(found.items()):
        for video in videos:
            if video['id'] not in before:
                print(f"  + {bout} ← [{video['language']}] {video['title']}")
    if found == state.get('videos') and channels == state.get('channels'):
        print('Sin cambios.')
        return 0
    if '--dry-run' not in sys.argv:
        payload = {'schemaVersion': 1, 'source': 'YouTube', 'synchronizedAt': datetime.now(timezone.utc).isoformat(), 'channels': channels, 'videos': found}
        TARGET.write_text(json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
