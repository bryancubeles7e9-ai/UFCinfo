"""After each official card, checks that everything that should follow it did, and emails the administrators if not.

13 hours after the main card started (after the morning and midday data runs) and again a day later if something was
still missing: official results for every bout, the Pick'em scored as final, the fighters' records updated for the card
(fighter-records.json «processedEventIds») and at least one Eurosport summary found. Each check is logged as a
«card_followup» line; the email goes only when something failed, once per check time.
"""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import threading
import time

from pickem import score, void

CHECKS = (timedelta(hours=13), timedelta(hours=37))
EVERY = 600


class CardFollowup:
    def __init__(self, data_folder, database, competition, admins, send=None, clock=time.time):
        self.folder, self.database, self.competition = Path(data_folder), database, competition
        self.admins, self.send, self.clock = admins, send, clock
        with database.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS card_followups (event_id TEXT NOT NULL, check_no INTEGER NOT NULL,
                checked_at INTEGER NOT NULL, ok INTEGER NOT NULL, PRIMARY KEY (event_id, check_no))""")

    def read(self, name):
        try:
            return json.loads((self.folder / name).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}

    def due(self):
        """(card, check number) pairs whose time has come and that were not done (nor made unnecessary) yet."""
        now = datetime.fromtimestamp(self.clock(), timezone.utc)
        pending = []
        with self.database.connect() as db:
            for event in self.read('ufc-events.json').get('events', []):
                if event.get('type') != 'official' or event.get('status') in ('cancelled', 'postponed'):
                    continue
                try:
                    main = datetime.fromisoformat(event['date'].replace('Z', '+00:00'))
                except (KeyError, ValueError):
                    continue
                done = {row['check_no']: row['ok'] for row in
                        db.execute("SELECT check_no, ok FROM card_followups WHERE event_id=?", (event['id'],))}
                if any(done.values()):
                    continue   # Everything was fine at an earlier check.
                for number, after in enumerate(CHECKS):
                    if number not in done and main + after <= now < main + after + timedelta(days=2):
                        pending.append((event, number))
                        break
        return pending

    def report(self, event):
        """What is missing for a card: a list of short sentences (empty when everything arrived)."""
        problems = []
        bouts = [b for b in event.get('bouts', []) if not void(b)]
        unresolved = [f"{b['red']} vs {b['blue']}" for b in bouts if b.get('winner') not in (b.get('red'), b.get('blue'))]
        if event.get('status') != 'completed':
            problems.append('La velada sigue sin resultados oficiales completos en la web.')
        elif unresolved:
            problems.append(f"Faltan resultados de {len(unresolved)} combate(s): {', '.join(unresolved[:5])}.")
        try:
            self.competition.leaderboard(event['id'])   # Brings the Pick'em copy of the card up to date.
            with self.database.connect() as db:
                row = db.execute('SELECT snapshot FROM pickem_events WHERE id=?', (event['id'],)).fetchone()
            # No copy: the card was never open in the Pick'em (nobody could play it), so there is nothing to score.
            if row and not score(json.loads(row['snapshot']), {})['final']:
                problems.append("El Pick'em todavía no ha cerrado la puntuación de esta velada.")
        except Exception as error:
            problems.append(f"No se pudo revisar el Pick'em ({type(error).__name__}).")
        if event['id'] not in (self.read('fighter-records.json').get('processedEventIds') or []):
            problems.append('Los récords de los luchadores no se han actualizado con esta velada.')
        videos = self.read('fight-videos.json').get('videos') or {}
        stored = any(key.startswith(event['id'] + '|') and any(isinstance(v, dict) and v.get('kind') == 'summary' for v in (items or []))
                     for key, items in videos.items())
        with self.database.connect() as db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            found = 'recent_videos' in tables and db.execute('SELECT 1 FROM recent_videos WHERE event_id=?', (event['id'],)).fetchone()
        if not stored and not found:
            problems.append('No se ha encontrado ningún resumen de Eurosport de esta velada.')
        return problems

    def recipients(self):
        admins = self.admins()
        with self.database.connect() as db:
            return [r['email'] for r in db.execute('SELECT username, email, email_verified FROM users')
                    if r['username'].lower() in admins and r['email'] and r['email_verified']]

    def check(self):
        sent = []
        for event, number in self.due():
            problems = self.report(event)
            with self.database.connect() as db:
                db.execute('INSERT OR REPLACE INTO card_followups VALUES (?,?,?,?)', (event['id'], number, int(self.clock()), int(not problems)))
            mailed = 0
            if problems and self.send:
                title = event.get('title') or event['id']
                again = ' (segunda revisión: sigue pendiente)' if number else ''
                body = (f"Revisión automática de {title}{again}:\n\n" + '\n'.join(f'- {p}' for p in problems) +
                        "\n\nLos datos se actualizan solos a las 8:00 y a las 14:00 (hora de España). Si sigue igual tras la "
                        "próxima actualización, revisa los registros de GitHub Actions («Actualizar eventos UFC»).")
                for to in self.recipients():
                    try:
                        self.send(to, f'CageInfo: falta algo tras {title}', body)
                        mailed += 1
                    except Exception as error:
                        print(f"card_followup email not sent: {type(error).__name__}", flush=True)
            print('card_followup ' + json.dumps({'event': event['id'], 'check': number + 1, 'ok': not problems,
                                                 'problems': len(problems), 'mailed': mailed}), flush=True)
            sent.append((event['id'], problems))
        return sent

    def start(self):
        def loop():
            while True:
                try:
                    self.check()
                except Exception as error:
                    print(f"card_followup error: {type(error).__name__}: {error}", flush=True)
                time.sleep(EVERY)
        threading.Thread(target=loop, name='card-followup', daemon=True).start()
