"""Warns the live-results administrators when a card is about to start and none of their robots is connected.

From three hours before the first block of an official card until five hours after its main card starts (so the whole
card is covered), every few minutes: for each
LIVE_ADMINS account with no robot heard from in the last 15 minutes (with its current key), one email per card
(when the account has a confirmed email and Gmail is configured) and one «robot_alert» line in Render's logs. «Tus
robots» shows the same warning (see card_state). /api/health/robot gives the same answer without account details
(public_state), and .github/workflows/robot-watch.yml opens a GitHub issue while no robot is connected during a card.
"""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import threading
import time

LEAD = timedelta(hours=3)      # How long before the first block the check starts.
ONLINE = 15 * 60               # A robot heard from in this many seconds counts as connected.
EVERY = 300                    # Seconds between checks.
AFTER = timedelta(hours=5)     # How long after the main card starts the check goes on (a main card lasts about 3 h).


def first_start(event):
    """When the first block of the card starts (early prelims), or four hours before the main card."""
    main = datetime.fromisoformat(event['date'].replace('Z', '+00:00'))
    starts = []
    for value in ((event.get('sectionSchedule') or {}).get('starts') or {}).values():
        try:
            starts.append(datetime.fromisoformat(str(value).replace('Z', '+00:00')))
        except ValueError:
            pass
    return min(starts) if starts else main - timedelta(hours=4), main


def madrid(moment):
    """«23:00» in Spain's time (UTC+1 in winter, UTC+2 in summer) without depending on the server's zone files."""
    try:
        from zoneinfo import ZoneInfo
        return moment.astimezone(ZoneInfo('Europe/Madrid')).strftime('%H:%M')
    except Exception:
        return moment.strftime('%H:%M UTC')


class RobotWatch:
    def __init__(self, events_file, database, admins, send=None, clock=time.time):
        self.events_file, self.database, self.admins, self.send, self.clock = Path(events_file), database, admins, send, clock
        with database.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS robot_alerts (user_id TEXT NOT NULL, event_id TEXT NOT NULL,
                sent_at INTEGER NOT NULL, PRIMARY KEY (user_id, event_id))""")

    def next_card(self):
        """The official card whose check window is open now (or the next one to open), with its first and main start."""
        now = datetime.fromtimestamp(self.clock(), timezone.utc)
        try:
            events = json.loads(self.events_file.read_text(encoding='utf-8'))['events']
        except (OSError, ValueError, KeyError):
            return None
        cards = []
        for event in events:
            if event.get('type') != 'official' or event.get('status') in ('completed', 'cancelled', 'postponed'):
                continue
            try:
                first, main = first_start(event)
            except (KeyError, ValueError, TypeError):
                continue
            if main + AFTER > now:
                cards.append((first, main, event))
        if not cards:
            return None
        first, main, event = min(cards, key=lambda card: card[0])
        return {'id': event['id'], 'title': event.get('title') or event['id'], 'first': first, 'main': main,
                'open': first - LEAD <= now, 'started': first <= now}

    def connected(self, db, user_id):
        """Whether one of the account's robots, with a key that still works, was heard from recently."""
        return db.execute("""SELECT 1 FROM robot_status JOIN robot_tokens ON robot_tokens.token_hash=robot_status.token_hash
            WHERE robot_status.user_id=? AND robot_status.last_seen>=?""", (user_id, int(self.clock()) - ONLINE)).fetchone() is not None

    def card_state(self, user_id):
        """For «Tus robots»: the next card and whether to warn that no robot is connected for it."""
        card = self.next_card()
        if not card:
            return None
        with self.database.connect() as db:
            ready = self.connected(db, user_id)
        return {'id': card['id'], 'title': card['title'], 'firstStart': int(card['first'].timestamp()),
                'mainStart': int(card['main'].timestamp()), 'warning': card['open'] and not ready}

    def public_state(self):
        """For the GitHub watch: whether a card's window is open and whether any administrator's robot is connected."""
        card = self.next_card()
        if not card or not card['open']:
            return {'watching': False, 'card': card['id'] if card else None}
        admins = self.admins()
        with self.database.connect() as db:
            connected = any(self.connected(db, user['id']) for user in db.execute("SELECT id, username FROM users").fetchall()
                            if user['username'].lower() in admins)
        return {'watching': True, 'card': card['id'], 'title': card['title'], 'firstStart': int(card['first'].timestamp()),
                'connected': connected}

    def check(self):
        """One pass: warns each administrator without a connected robot, once per card."""
        card = self.next_card()
        if not card or not card['open']:
            return []
        admins = self.admins()
        warned = []
        with self.database.connect() as db:
            for user in db.execute("SELECT id, username, email, email_verified FROM users").fetchall():
                if user['username'].lower() not in admins or self.connected(db, user['id']):
                    continue
                if db.execute("SELECT 1 FROM robot_alerts WHERE user_id=? AND event_id=?", (user['id'], card['id'])).fetchone():
                    continue
                db.execute("INSERT INTO robot_alerts VALUES (?,?,?)", (user['id'], card['id'], int(self.clock())))
                warned.append(user)
        for user in warned:
            mailed = False
            if self.send and user['email'] and user['email_verified']:
                subject = f"CageInfo: ningún robot conectado para {card['title']}"
                when = (f"{card['title']} está en marcha" if card['started'] else
                        f"{card['title']} empieza a las {madrid(card['first'])} (hora de España)")
                body = (f"Hola, {user['username']}:\n\n{when} y ninguno de tus robots de resultados está conectado.\n\n"
                        "Si es el del servidor: entra con «ssh ubuntu@IP-del-servidor» y ejecuta «sudo systemctl restart "
                        "ufcinfo-robot» (o reinicia el servidor desde el panel de OVH). Si es el del PC, enciéndelo o "
                        "ejecuta «python ufcinfo_robot.py --instalar».\n\nEn «Tu cuenta» › «Tus robots» verás cuándo "
                        "vuelve a conectarse. Este aviso se envía una sola vez por velada.")
                try:
                    self.send(user['email'], subject, body)
                    mailed = True
                except Exception as error:   # The log line below still records the warning.
                    print(f"robot_alert email not sent: {type(error).__name__}", flush=True)
            print("robot_alert " + json.dumps({'event': card['id'], 'mailed': mailed}), flush=True)
        return [user['id'] for user in warned]

    def start(self):
        def loop():
            while True:
                try:
                    self.check()
                except Exception as error:   # Never stop the watch over one bad pass.
                    print(f"robot_watch error: {type(error).__name__}: {error}", flush=True)
                time.sleep(EVERY)
        threading.Thread(target=loop, name='robot-watch', daemon=True).start()
