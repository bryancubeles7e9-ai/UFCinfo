"""Octagon website and same-origin account API. Python standard library only."""
import argparse
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import gzip
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import shutil
import tempfile
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from html import escape
from http.cookies import SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from live_results import LiveResults
from recent_summaries import RecentSummaries
from robot_watch import RobotWatch
from card_followup import CardFollowup
from admin_panel import AdminPanel, robot_availability, restart_pending
from robot_script import robot_script, robot_pc_script, ROBOT_PC_VERSION
from pathlib import Path
from urllib.parse import urlsplit, unquote, parse_qs, urlencode
from urllib.request import Request, urlopen
import base64
import smtplib
from email.message import EmailMessage
from email.utils import formataddr
from pickem import Competition, PickemError
from adsense import publisher_id, ads_txt

ROOT = Path(__file__).resolve().parent
SESSION_SECONDS = 30 * 24 * 60 * 60
COOKIE = "octagon_session"
MAX_BODY = 16_384
MIN_FREE_DISK = 50 * 1024 * 1024
CLIENT_ERROR_LIMIT = (20, 500)  # Per address and in total, per hour.
# «Continuar con Google» (OpenID Connect, authorization-code flow). Enabled when Render has GOOGLE_CLIENT_ID and
# GOOGLE_CLIENT_SECRET; the redirect URI to register in Google Cloud is <public origin>/api/auth/google/callback.
GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
OAUTH_COOKIE = "octagon_oauth"
SIGNUP_COOKIE = "octagon_google_signup"
OAUTH_SECONDS = 600
# Account emails (verify an address, reset a password) through Gmail with an app password: SMTP_USER and
# SMTP_PASSWORD in Render. Without them the options are hidden.
SMTP_HOST, SMTP_PORT = "smtp.gmail.com", 587
RESET_SECONDS = 3600
VERIFY_SECONDS = 24 * 3600
EMAIL_PATTERN = re.compile(r"[^@\s<>\"'(),;:]+@[^@\s<>\"'(),;:]+\.[a-z]{2,}", re.I)
SIGNUP_SECONDS = 1800
# Text assets are sent gzip-compressed: the fighter catalogue alone drops from about 1 MB to under 200 KB.
COMPRESSIBLE = {".js", ".mjs", ".css", ".json", ".html", ".svg", ".txt", ".xml", ".webmanifest"}
_compressed = {}
_compressed_lock = threading.Lock()


def compressed_file(target):
    """Returns (gzip bytes, etag) for a file, reusing the result until the file changes."""
    stat = target.stat()
    key = (stat.st_mtime_ns, stat.st_size)
    with _compressed_lock:
        cached = _compressed.get(target)
    if cached and cached[0] == key:
        return cached[1], cached[2]
    payload = gzip.compress(target.read_bytes(), compresslevel=6, mtime=0)
    etag = f'W/"{stat.st_mtime_ns:x}-{stat.st_size:x}"'
    with _compressed_lock:
        _compressed[target] = (key, payload, etag)
    return payload, etag


_share = {"key": None, "data": {}}


def share_index():
    """assets/data/share-index.json (built by scripts/build-share-index.mjs), reloaded when it changes."""
    target = ROOT / "assets/data/share-index.json"
    try:
        stat = target.stat()
        key = (stat.st_mtime_ns, stat.st_size)
        if _share["key"] != key:
            _share.update(key=key, data=json.loads(target.read_text()))
    except (OSError, ValueError):
        return {}
    return _share["data"]


_poster = {"key": None, "value": None}


def home_poster():
    """Poster of the next main event, preloaded on the home page because it is the largest image."""
    target = ROOT / "assets/data/ufc-events.json"
    try:
        stat = target.stat()
        key = (stat.st_mtime_ns, stat.st_size, int(time.time() // 600))
        if _poster["key"] != key:
            now = time.time()
            events = [e for e in json.loads(target.read_text()).get("events", [])
                      if e.get("type") == "official" and e.get("status") in ("live", "scheduled", "announced")]
            def starts(event):
                try:
                    return datetime.fromisoformat(event["date"].replace("Z", "+00:00")).timestamp()
                except (KeyError, ValueError):
                    return float("inf")
            events = sorted((e for e in events if e.get("status") == "live" or starts(e) > now - 6 * 3600),
                            key=lambda e: (e.get("status") != "live", starts(e)))
            poster = events[0].get("poster") if events else None
            _poster.update(key=key, value=poster if isinstance(poster, str) and re.fullmatch(r"assets/images/events/[\w.-]+", poster) else None)
    except (OSError, ValueError):
        return None
    return _poster["value"]


def share_pages():
    data = share_index()
    return ([f"luchadores/{slug}" for slug in data.get("fighters", {})] + [f"carteleras/{slug}" for slug in data.get("events", {})]
            + [f"rankings/{slug}" for slug in data.get("rankings", {})])


def accepts_gzip(header):
    for part in (header or "").split(","):
        name, _, params = part.strip().partition(";")
        if name.strip().lower() in {"gzip", "*"}:
            return params.replace(" ", "").lower() not in {"q=0", "q=0.0", "q=0.00", "q=0.000"}
    return False


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=131072, r=8, p=1, maxmem=256 * 1024 * 1024)


class APIError(Exception):
    def __init__(self, status, message, **fields):
        self.status, self.body = status, {"error": message, **fields}


def client_address(peer, connecting):
    """The visitor's address. Render sits behind Cloudflare, so the socket only sees an internal proxy address.
    Cloudflare puts the visitor's real address in CF-Connecting-IP and always overwrites any value the visitor
    sends (X-Forwarded-For can carry made-up addresses, so it is not used). Checked in Render's logs on 11/12/2026:
    the header matches the first X-Forwarded-For entry, and the second one is Render's own edge. Without a proxy in
    between (the socket's address is public), the header is ignored."""
    try:
        if ipaddress.ip_address(peer).is_global:
            return peer
        return str(ipaddress.ip_address((connecting or "").strip()))
    except ValueError:
        return peer


def coming_soon_hosts():
    """Domains that show coming-soon.html instead of the site, e.g. "ufcinfo.com,www.ufcinfo.com"."""
    return {host.strip().lower() for host in os.environ.get("COMING_SOON_HOSTS", "").split(",") if host.strip()}


def launch_time():
    """LAUNCH_AT for the countdown, e.g. "2027-02-01 20:00" (Spanish time unless it carries its own offset); "" when unset or invalid."""
    text = os.environ.get("LAUNCH_AT", "").strip()
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return ""
    if moment.tzinfo is None:
        try:
            moment = moment.replace(tzinfo=ZoneInfo("Europe/Madrid"))
        except Exception:   # No time zone database on the machine: winter time in Spain.
            moment = moment.replace(tzinfo=timezone(timedelta(hours=1)))
    return moment.isoformat()


def launch_origin():
    """OCTAGON_LAUNCH_ORIGIN, e.g. "https://cageinfo.com": the site's address from LAUNCH_AT on; "" when unset or invalid."""
    text = os.environ.get("OCTAGON_LAUNCH_ORIGIN", "").strip().rstrip("/")
    parsed = urlsplit(text)
    if parsed.scheme != "https" or not parsed.hostname or parsed.path or parsed.query or parsed.fragment:
        return ""
    return text


def launched(now=None):
    """True from LAUNCH_AT on when OCTAGON_LAUNCH_ORIGIN is set: the site then moves there by itself, with no deploy."""
    when = launch_time()
    if not when or not launch_origin():
        return False
    return (now or datetime.now(timezone.utc)) >= datetime.fromisoformat(when)


def site_owner():
    """The one account that sees the control panel (/admin), set in Render as SITE_OWNER="username"."""
    return os.environ.get("SITE_OWNER", "").strip().lower()


def live_admins():
    """Usernames allowed to mark results during a card, set in Render as LIVE_ADMINS="name1,name2"."""
    return {name.strip().lower() for name in os.environ.get("LIVE_ADMINS", "").split(",") if name.strip()}


LIVE_OUTCOMES = {"draw": "Empate", "nc": "Sin resultado (No contest)"}


def bout_pair(red, blue):
    return "|".join(sorted(re.sub(r"\s+", " ", str(name)).strip().lower() for name in (red, blue)))


class Database:
    def __init__(self, path):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
              PRAGMA journal_mode=WAL;
              CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, salt BLOB NOT NULL,
                password BLOB NOT NULL, favorites TEXT NOT NULL DEFAULT '[]',
                revision INTEGER NOT NULL DEFAULT 0, updated_at INTEGER NOT NULL);
              CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id),
                csrf TEXT NOT NULL, expires_at INTEGER NOT NULL);
              CREATE INDEX IF NOT EXISTS session_user ON sessions(user_id);
              CREATE TABLE IF NOT EXISTS auth_attempts (
                scope TEXT NOT NULL, at INTEGER NOT NULL);
              CREATE INDEX IF NOT EXISTS attempt_scope ON auth_attempts(scope, at);
            """)
            # Upgrade existing email accounts without changing IDs, passwords or sessions.
            columns = {row["name"] for row in db.execute("PRAGMA table_info(users)")}
            if "email" in columns and "username" not in columns:
                db.execute("ALTER TABLE users RENAME COLUMN email TO username")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS unique_username ON users(username COLLATE NOCASE)")
            columns = {row["name"] for row in db.execute("PRAGMA table_info(users)")}
            for column, definition in (("email", "TEXT"), ("email_verified", "INTEGER NOT NULL DEFAULT 0"),
                                       ("google_sub", "TEXT"), ("has_password", "INTEGER NOT NULL DEFAULT 1"),
                                       ("created_at", "INTEGER")):   # Sign-up time; accounts made before it was kept have none.
                if column not in columns:
                    db.execute(f"ALTER TABLE users ADD COLUMN {column} {definition}")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS unique_google ON users(google_sub) WHERE google_sub IS NOT NULL")
            # One-time links sent by email (verify an address, reset a password); only their hash is stored.
            db.execute("""CREATE TABLE IF NOT EXISTS email_tokens (
                token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), purpose TEXT NOT NULL,
                email TEXT NOT NULL, expires_at INTEGER NOT NULL)""")
            # One-time states of the Google sign-in (login, link, pending sign-up); only their hash is stored.
            db.execute("""CREATE TABLE IF NOT EXISTS oauth_states (
                state_hash TEXT PRIMARY KEY, purpose TEXT NOT NULL, user_id TEXT, payload TEXT, expires_at INTEGER NOT NULL)""")
            # Results sent by the live results robot during a card (robot_script.py), one row per bout.
            db.execute("""CREATE TABLE IF NOT EXISTS live_marks (
                event_id TEXT NOT NULL, pair TEXT NOT NULL, red TEXT NOT NULL, blue TEXT NOT NULL, winner TEXT,
                outcome TEXT, method TEXT, round TEXT, updated_at INTEGER NOT NULL, updated_by TEXT NOT NULL,
                PRIMARY KEY (event_id, pair))""")
            # Live results robot (robot_script.py): one-time install codes and the robot keys they become; only
            # hashes are stored.
            db.execute("""CREATE TABLE IF NOT EXISTS robot_codes (
                code_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), expires_at INTEGER NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS robot_tokens (
                token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), created_at INTEGER NOT NULL)""")
            # Each kind of robot (browser «browser», PC «pc») has its own key: installing one keeps the other working.
            for table in ("robot_codes", "robot_tokens"):
                if "kind" not in {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}:
                    db.execute(f"ALTER TABLE {table} ADD COLUMN kind TEXT NOT NULL DEFAULT 'browser'")
            # What each running robot last reported (one row per robot name: a PC, a server, the browser), shown in
            # «Tu cuenta» so the administrator sees which of them are working.
            db.execute("""CREATE TABLE IF NOT EXISTS robot_status (
                user_id TEXT NOT NULL REFERENCES users(id), name TEXT NOT NULL, kind TEXT NOT NULL, token_hash TEXT NOT NULL,
                version INTEGER, state TEXT, detail TEXT, event_id TEXT, last_seen INTEGER NOT NULL, last_sent INTEGER,
                check_ok INTEGER, check_at INTEGER, check_detail TEXT, PRIMARY KEY (user_id, name))""")
            # «Comprobar ahora» in Tus robots: when it was asked for (the robot does it on its next contact).
            if "check_requested" not in {r[1] for r in db.execute("PRAGMA table_info(robot_status)")}:
                db.execute("ALTER TABLE robot_status ADD COLUMN check_requested INTEGER")
            # Which computer a PC robot runs on (version 5+): two computers with the same name stay two robots.
            if "machine" not in {r[1] for r in db.execute("PRAGMA table_info(robot_status)")}:
                db.execute("ALTER TABLE robot_status ADD COLUMN machine TEXT")
            # Version 6: what the robot's computer is like and its latest log lines (JSON), when it started and
            # «Reiniciar» asked for in Tus robots (the robot restarts on its next contact outside a card).
            columns = {r[1] for r in db.execute("PRAGMA table_info(robot_status)")}
            for column, kind in (("system", "TEXT"), ("log", "TEXT"), ("started_at", "INTEGER"), ("restart_requested", "INTEGER"),
                                 ("address", "TEXT"), ("check_seconds", "REAL")):
                if column not in columns:
                    db.execute(f"ALTER TABLE robot_status ADD COLUMN {column} {kind}")
            # One row per robot and 5-minute slot in which it reported: its availability in Tus robots (kept 8 days).
            db.execute("""CREATE TABLE IF NOT EXISTS robot_beats (user_id TEXT NOT NULL, name TEXT NOT NULL, slot INTEGER NOT NULL,
                PRIMARY KEY (user_id, name, slot))""")
            # Keys replaced by a new download (kept 60 days) and the robots still trying them: «Tus robots» then says
            # «this robot tried with an old key» instead of the robot simply not appearing.
            db.execute("""CREATE TABLE IF NOT EXISTS robot_old_tokens (token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL,
                kind TEXT NOT NULL, replaced_at INTEGER NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS robot_rejected (user_id TEXT NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL,
                last_seen INTEGER NOT NULL, PRIMARY KEY (user_id, name))""")
            self.apply_renames(db, os.environ.get("ACCOUNT_RENAMES", ""))
        os.chmod(self.path, 0o600)

    @staticmethod
    def apply_renames(db, setting):
        """Owner-requested username changes, set in Render as ACCOUNT_RENAMES="old:new,old2:new2".

        The account keeps its id, password, sessions, followed fighters and Pick'em entries; only the name used to sign in
        and shown in the leaderboard changes. Safe to leave in place: once renamed, the old name no longer exists."""
        for pair in filter(None, (item.strip() for item in setting.split(","))):
            old, _, new = (part.strip().lower() for part in pair.partition(":"))
            if not re.fullmatch(r"[a-z0-9_\-]{3,24}", new or ""):
                print(f"Cambio de nombre ignorado: «{new}» no es un nombre de usuario válido.", flush=True)
                continue
            row = db.execute("SELECT id FROM users WHERE username = ? COLLATE NOCASE", (old,)).fetchone()
            if not row:
                continue   # Already renamed, or no such account.
            taken = db.execute("SELECT id FROM users WHERE username = ? COLLATE NOCASE AND id != ?", (new, row[0])).fetchone()
            if taken:
                print(f"Cambio de nombre ignorado: «{new}» ya pertenece a otra cuenta.", flush=True)
                continue
            db.execute("UPDATE users SET username = ? WHERE id = ?", (new, row[0]))
            print(f"Cuenta renombrada: {old} → {new}", flush=True)

    def health(self):
        checks = {}
        try:
            with self.connect() as db:
                db.execute("SELECT COUNT(*) FROM users").fetchone()
                checks["database"] = True
                db.execute("BEGIN IMMEDIATE")  # Proves the write lock is available; rolled back below.
                db.rollback()
                checks["writable"] = True
        except sqlite3.Error:
            checks.setdefault("database", False)
            checks.setdefault("writable", False)
        free = shutil.disk_usage(Path(self.path).parent).free
        checks["disk"] = free >= MIN_FREE_DISK
        return all(checks.values()), {**checks, "freeMB": free // (1024 * 1024)}

    def backup_bytes(self):
        """A consistent copy of the live database, taken without stopping the site."""
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "backup.sqlite3"
            source, copy = sqlite3.connect(self.path, timeout=10), sqlite3.connect(target)
            try:
                source.backup(copy)
            finally:
                copy.close(); source.close()
            return target.read_bytes()

    def snapshot(self, folder, day, keep=7):
        """Keep one verified copy per day next to the database (the latest `keep` days).

        A quick way back after a bad change; the encrypted weekly-to-daily copies in
        GitHub (backup.yml) cover losing the whole disk.
        """
        folder = Path(folder)
        target = folder / f"accounts-{day}.sqlite3"
        if target.exists():
            return None
        folder.mkdir(parents=True, exist_ok=True)
        size = Path(self.path).stat().st_size if Path(self.path).exists() else 0
        if shutil.disk_usage(folder).free < MIN_FREE_DISK + size:
            raise OSError("not enough free disk for a local copy")
        partial = folder / (target.name + ".partial")
        source, copy = sqlite3.connect(self.path, timeout=10), sqlite3.connect(partial)
        try:
            source.backup(copy)
            if copy.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise sqlite3.DatabaseError("local copy failed its integrity check")
        finally:
            copy.close(); source.close()
        partial.replace(target)
        for old in sorted(folder.glob("accounts-*.sqlite3"))[:-keep]:
            old.unlink()
        return target

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def rate_limit(self, ip, username):
        now = int(time.time())
        scopes = [("ip:" + ip, 30), ("username:" + username, 10)]
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM auth_attempts WHERE at < ?", (now - 900,))
            for scope, maximum in scopes:
                count = db.execute("SELECT COUNT(*) FROM auth_attempts WHERE scope=?", (scope,)).fetchone()[0]
                if count >= maximum:
                    raise APIError(429, "Demasiados intentos. Espera 15 minutos antes de volver a intentarlo.")
            db.executemany("INSERT INTO auth_attempts VALUES (?, ?)", [(scope, now) for scope, _ in scopes])


def mail_settings():
    user, password = os.environ.get("SMTP_USER", "").strip(), os.environ.get("SMTP_PASSWORD", "").replace(" ", "")
    return (user, password) if user and password else None


MAIL_TEXT = {
    "es": {
        "verify": ("Confirma tu email en CageInfo", "Hola, {name}:\n\nPara confirmar que este es tu email en CageInfo, abre este enlace (válido 24 horas):\n{link}\n\nCon tu email confirmado podrás recuperar tu contraseña si la olvidas.\nSi no has sido tú, ignora este mensaje."),
        "reset": ("Cambia tu contraseña de CageInfo", "Hola, {name}:\n\nHemos recibido una petición para cambiar la contraseña de tu cuenta de CageInfo. Abre este enlace para elegir una nueva (válido 1 hora, un solo uso):\n{link}\n\nSi no lo has pedido tú, ignora este mensaje: tu contraseña no cambia."),
        "footer": "CageInfo · Mensaje automático de tu cuenta; no respondas a este email.",
    },
    "en": {
        "verify": ("Confirm your email on CageInfo", "Hi {name},\n\nTo confirm this is your email on CageInfo, open this link (valid for 24 hours):\n{link}\n\nWith a confirmed email you can recover your password if you forget it.\nIf this wasn't you, ignore this message."),
        "reset": ("Change your CageInfo password", "Hi {name},\n\nWe received a request to change the password of your CageInfo account. Open this link to choose a new one (valid for 1 hour, single use):\n{link}\n\nIf you didn't ask for it, ignore this message: your password stays the same."),
        "footer": "CageInfo · Automatic message about your account; do not reply to this email.",
    },
    "ca": {
        "verify": ("Confirma el teu correu a CageInfo", "Hola, {name}:\n\nPer confirmar que aquest és el teu correu a CageInfo, obre aquest enllaç (vàlid 24 hores):\n{link}\n\nAmb el correu confirmat podràs recuperar la contrasenya si l’oblides.\nSi no has estat tu, ignora aquest missatge."),
        "reset": ("Canvia la contrasenya de CageInfo", "Hola, {name}:\n\nHem rebut una petició per canviar la contrasenya del teu compte de CageInfo. Obre aquest enllaç per triar-ne una de nova (vàlid 1 hora, un sol ús):\n{link}\n\nSi no ho has demanat tu, ignora aquest missatge: la contrasenya no canvia."),
        "footer": "CageInfo · Missatge automàtic del teu compte; no responguis aquest correu.",
    },
}


def send_mail(to, purpose, name, link, language="es"):
    """Send one account email through Gmail (STARTTLS). Raises OSError/SMTPException when it cannot."""
    settings = mail_settings()
    if not settings:
        raise OSError("Account emails are not configured")
    texts = MAIL_TEXT.get(language, MAIL_TEXT["es"])
    subject, body = texts[purpose]
    message = EmailMessage()
    message["From"] = formataddr(("CageInfo", settings[0]))
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body.format(name=name, link=link) + "\n\n— " + texts["footer"])
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as smtp:
        smtp.starttls()
        smtp.login(*settings)
        smtp.send_message(message)


def send_notice(to, subject, body):
    """A plain notice to an administrator (robot watch) through the same Gmail account as the account emails."""
    settings = mail_settings()
    if not settings:
        raise OSError("Emails are not configured")
    message = EmailMessage()
    message["From"] = formataddr(("CageInfo", settings[0]))
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body + "\n\n— CageInfo · Aviso automático para administradores; no respondas a este email.")
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as smtp:
        smtp.starttls()
        smtp.login(*settings)
        smtp.send_message(message)


def google_settings():
    client_id, secret = os.environ.get("GOOGLE_CLIENT_ID", "").strip(), os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
    return (client_id, secret) if client_id and secret else None


def google_identity(code, redirect_uri, settings, now=None):
    """Exchange the authorization code at Google's token endpoint and read the ID token.

    The token comes straight from Google over TLS in answer to our own client secret, so its claims can be read
    without verifying the signature (OpenID Connect Core 3.1.3.7); issuer, audience, expiry and the verified email
    are still checked."""
    client_id, secret = settings
    body = urlencode({"code": code, "client_id": client_id, "client_secret": secret,
                      "redirect_uri": redirect_uri, "grant_type": "authorization_code"}).encode()
    request = Request(GOOGLE_TOKEN, data=body, headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"})
    with urlopen(request, timeout=10) as response:
        token = json.load(response).get("id_token", "")
    try:
        payload = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except (IndexError, ValueError):
        raise ValueError("Google answered without a valid ID token")
    now = now or time.time()
    if claims.get("iss") not in {"https://accounts.google.com", "accounts.google.com"} or claims.get("aud") != client_id:
        raise ValueError("ID token issued for another client")
    if not isinstance(claims.get("exp"), (int, float)) or claims["exp"] < now:
        raise ValueError("Expired ID token")
    email = claims.get("email")
    if not claims.get("sub") or not isinstance(email, str) or claims.get("email_verified") not in (True, "true"):
        raise ValueError("Google account without a verified email")
    return {"sub": str(claims["sub"]), "email": email.strip().lower(), "name": str(claims.get("name") or "")}


def suggested_username(email, name=""):
    base = re.sub(r"[^a-z0-9_\-]+", "", (email.split("@")[0] if email else name).lower())[:20]
    return base if len(base) >= 3 else (base + "fan")[:20]


def make_handler(database, public_origin, fighter_ids):
    secure = public_origin.startswith("https://")
    allowed_origins = {public_origin}
    parsed = urlsplit(public_origin)
    if parsed.hostname in {"localhost", "127.0.0.1"}:
        allowed_origins.add(f"{parsed.scheme}://{'localhost' if parsed.hostname == '127.0.0.1' else '127.0.0.1'}:{parsed.port}")
    allowed_hosts = {urlsplit(origin).netloc for origin in allowed_origins}
    configured_origin = public_origin

    def current_origin():
        """The address used in links, emails and Google sign-in: the new domain once the launch time has passed."""
        return launch_origin() if launched() else configured_origin

    def origins_now():
        # After the launch the old address keeps answering the API (robots, GitHub checks, backups).
        return allowed_origins | {launch_origin()} if launched() else allowed_origins

    def hosts_now():
        return {urlsplit(origin).netloc for origin in origins_now()}
    password_slots = threading.BoundedSemaphore(2)
    competition = Competition(database, ROOT / "assets/data/ufc-events.json")
    live_results = LiveResults(ROOT / "assets/data/ufc-events.json")
    recent_summaries = RecentSummaries(ROOT / "assets/data/ufc-events.json", database)
    robot_watch = RobotWatch(ROOT / "assets/data/ufc-events.json", database, live_admins, send_notice)
    test_email_sent, test_email_lock = {}, threading.Lock()   # «Correo de prueba»: at most one a minute per account.
    card_followup = CardFollowup(ROOT / "assets/data", database, competition, live_admins, send_notice)
    admin = AdminPanel(ROOT, database, competition, robot_watch, live_admins, site_owner, ROBOT_PC_VERSION)
    visit_limits = {"window": 0, "total": 0, "by_address": {}}
    visit_lock = threading.Lock()

    def accept_visit(address):
        """At most 300 page views an hour from one address and 30,000 in all, so nobody can inflate the count."""
        hour = int(time.time() // 3600)
        with visit_lock:
            if visit_limits["window"] != hour:
                visit_limits.update(window=hour, total=0, by_address={})
            seen = visit_limits["by_address"].get(address, 0)
            if seen >= 300 or visit_limits["total"] >= 30_000:
                return False
            visit_limits["by_address"][address] = seen + 1
            visit_limits["total"] += 1
            return True

    client_errors = {"window": 0, "total": 0, "by_address": {}}
    client_errors_lock = threading.Lock()

    def accept_client_error(address):
        """Hourly caps keep a broken page or a script from flooding the logs."""
        hour = int(time.time() // 3600)
        with client_errors_lock:
            if client_errors["window"] != hour:
                client_errors.update(window=hour, total=0, by_address={})
            per_address = client_errors["by_address"].get(address, 0)
            if per_address >= CLIENT_ERROR_LIMIT[0] or client_errors["total"] >= CLIENT_ERROR_LIMIT[1]:
                return False
            client_errors["by_address"][address] = per_address + 1
            client_errors["total"] += 1
            return True

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(ROOT), **kwargs)

        def end_headers(self):
            # Assets use stable URLs: revalidate after deployments to avoid mixing versions.
            if urlsplit(self.path).path.startswith('/assets/fonts/'):
                # Font files carry a content hash in their name, so they never change.
                self.send_header('Cache-Control', 'public, max-age=31536000, immutable')
            elif urlsplit(self.path).path.startswith('/assets/images/fighter-variants/'):
                # Named after a hash of their content.
                self.send_header('Cache-Control', 'public, max-age=31536000, immutable')
            elif urlsplit(self.path).path.startswith('/assets/images/'):
                # Photos rarely change: reuse them for an hour, then refresh them in the background.
                self.send_header('Cache-Control', 'public, max-age=3600, stale-while-revalidate=604800')
            elif urlsplit(self.path).path.startswith('/assets/'):
                self.send_header('Cache-Control', 'no-cache')
            if urlsplit(self.path).path == '/assets/sw.js':
                self.send_header('Service-Worker-Allowed', '/')
            if getattr(self, 'vary', None):
                # The same photo URL may be answered with a WebP copy for other browsers.
                self.send_header('Vary', self.vary)
                self.vary = None
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
            self.send_header("X-Frame-Options", "SAMEORIGIN")
            if os.environ.get("OCTAGON_PREVIEW"):
                # Test copy of the site (its own throwaway data): search engines must not list it.
                self.send_header("X-Robots-Tag", "noindex, nofollow")
            super().end_headers()

        def log_message(self, format, *args):
            # API URLs contain no credentials; do not log request bodies or cookies.
            super().log_message(format, *args)

        def json_response(self, status, body, cookie=None):
            payload = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            # Larger answers (Pick'em state and rankings, account export) travel compressed.
            if len(payload) > 1400 and accepts_gzip(self.headers.get("Accept-Encoding")):
                payload = gzip.compress(payload, compresslevel=6, mtime=0)
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Vary", "Accept-Encoding")
            self.send_header("Content-Length", str(len(payload)))
            for value in ([cookie] if isinstance(cookie, str) else cookie or []):
                self.send_header("Set-Cookie", value)
            self.end_headers()
            self.wfile.write(payload)

        def plain_cookie(self, name, value="", seconds=0):
            return f"{name}={value}; Path=/api/auth/google; HttpOnly; SameSite=Lax; Max-Age={seconds}" + ("; Secure" if secure else "")

        def read_cookie(self, name):
            try:
                cookie = SimpleCookie(self.headers.get("Cookie", ""))
                return cookie[name].value if name in cookie else ""
            except Exception:
                return ""

        def redirect(self, location, cookies=()):
            self.send_response(302)
            self.send_header("Location", location)
            self.send_header("Cache-Control", "no-store")
            for value in cookies:
                self.send_header("Set-Cookie", value)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def start_session(self, user_id):
            """New session for the account (replacing this browser's previous one); returns its cookie and CSRF token."""
            token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
            with database.connect() as db:
                db.execute("DELETE FROM sessions WHERE expires_at<=?", (int(time.time()),))
                old = self.session_token()
                if old:
                    db.execute("DELETE FROM sessions WHERE token_hash=?", (hashlib.sha256(old.encode()).hexdigest(),))
                db.execute("INSERT INTO sessions VALUES (?,?,?,?)", (hashlib.sha256(token.encode()).hexdigest(), user_id, csrf, int(time.time()) + SESSION_SECONDS))
            return self.cookie(token), csrf

        def send_link(self, account, purpose, email, language=None, background=False):
            """Store a one-time link for the account and email it; resets go out in the background (same answer time)."""
            token = secrets.token_urlsafe(32)
            seconds = RESET_SECONDS if purpose == "reset" else VERIFY_SECONDS
            with database.connect() as db:
                db.execute("DELETE FROM email_tokens WHERE expires_at<=? OR (user_id=? AND purpose=?)", (int(time.time()), account["id"], purpose))
                db.execute("INSERT INTO email_tokens VALUES (?,?,?,?,?)", (hashlib.sha256(token.encode()).hexdigest(), account["id"], purpose, email, int(time.time()) + seconds))
            link = f"{current_origin()}/?cuenta={'restablecer' if purpose == 'reset' else 'verificar'}&token={token}"
            language = language if language in MAIL_TEXT else "es"
            def deliver():
                try:
                    send_mail(email, purpose, account["username"], link, language)
                except (OSError, smtplib.SMTPException) as error:
                    print(f"Account email not sent ({purpose}): {type(error).__name__}: {error}", flush=True)
                    if not background:
                        raise APIError(502, "No se pudo enviar el email. Inténtalo más tarde.")
            if background:
                threading.Thread(target=deliver, daemon=True).start()
            else:
                deliver()

        def take_token(self, value, purpose):
            """A valid one-time email link of this purpose, consumed as it is read."""
            if not isinstance(value, str) or not 20 <= len(value) <= 100:
                raise APIError(400, "El enlace no es válido.")
            digest = hashlib.sha256(value.encode()).hexdigest()
            with database.connect() as db:
                row = db.execute("SELECT * FROM email_tokens WHERE token_hash=? AND purpose=?", (digest, purpose)).fetchone()
                if row:
                    db.execute("DELETE FROM email_tokens WHERE token_hash=?", (digest,))
            if not row or row["expires_at"] <= time.time():
                raise APIError(410, "El enlace ha caducado o ya se usó. Pide uno nuevo.")
            return dict(row)

        def take_state(self, value, purposes):
            """A one-time Google state of these purposes, deleted as it is read (None when unknown or expired)."""
            if not value:
                return None
            digest = hashlib.sha256(value.encode()).hexdigest()
            with database.connect() as db:
                db.execute("DELETE FROM oauth_states WHERE expires_at<=?", (int(time.time()),))
                row = db.execute("SELECT * FROM oauth_states WHERE state_hash=?", (digest,)).fetchone()
                if row and row["purpose"] in purposes:
                    db.execute("DELETE FROM oauth_states WHERE state_hash=?", (digest,))
                    return dict(row)
            return None

        def google_route(self, path):
            """Browser navigations of «Continuar con Google»: they end in a redirect back to the site."""
            if self.headers.get("Host") not in hosts_now():
                raise APIError(403, "Origen no permitido.")
            settings = google_settings()
            back = lambda result: "/?cuenta=" + result
            if not settings:
                return self.redirect(back("google-no-disponible"))
            query = parse_qs(urlsplit(self.path).query)
            if path == "/api/auth/google/start":
                linking = query.get("link") == ["1"]
                row = self.session(False) if linking else None
                if linking and not row:
                    return self.redirect(back("google-error"))
                state = secrets.token_urlsafe(32)
                with database.connect() as db:
                    db.execute("INSERT INTO oauth_states VALUES (?,?,?,?,?)", (hashlib.sha256(state.encode()).hexdigest(),
                               "link" if linking else "login", row["id"] if row else None, None, int(time.time()) + OAUTH_SECONDS))
                params = {"client_id": settings[0], "redirect_uri": current_origin() + "/api/auth/google/callback", "response_type": "code",
                          "scope": "openid email profile", "state": state, "prompt": "select_account"}
                return self.redirect(GOOGLE_AUTH + "?" + urlencode(params), [self.plain_cookie(OAUTH_COOKIE, state, OAUTH_SECONDS)])
            # Callback: the state must match this browser's cookie and an unused stored state.
            state = (query.get("state") or [""])[0]
            clear = [self.plain_cookie(OAUTH_COOKIE)]
            stored = self.take_state(state, {"login", "link"}) if state and hmac.compare_digest(state, self.read_cookie(OAUTH_COOKIE)) else None
            if not stored:
                return self.redirect(back("google-error"), clear)
            if query.get("error") or not query.get("code"):
                return self.redirect(back("google-cancelado"), clear)
            database.rate_limit(self.visitor_ip(), "google")
            try:
                identity = google_identity(query["code"][0], current_origin() + "/api/auth/google/callback", settings)
            except (OSError, ValueError) as error:
                print(f"Google sign-in failed: {error}", flush=True)
                return self.redirect(back("google-error"), clear)
            # Every change is committed (the «with» block ends) before the browser is redirected: the page asks for the
            # session as soon as it loads.
            if stored["purpose"] == "link":
                current = self.session(False)
                with database.connect() as db:
                    owner = db.execute("SELECT id FROM users WHERE google_sub=?", (identity["sub"],)).fetchone()
                    if not current or current["id"] != stored["user_id"]:
                        result = "google-error"
                    elif owner and owner["id"] != current["id"]:
                        result = "google-en-uso"
                    else:
                        db.execute("""UPDATE users SET google_sub=?, email=COALESCE(email, ?), email_verified=CASE WHEN email IS NULL OR email=? THEN 1 ELSE email_verified END
                                      WHERE id=?""", (identity["sub"], identity["email"], identity["email"], current["id"]))
                        result = "google-vinculado"
                return self.redirect(back(result), clear)
            with database.connect() as db:
                owner = db.execute("SELECT id FROM users WHERE google_sub=?", (identity["sub"],)).fetchone()
                if not owner:
                    # Same verified email as an existing account: it is the same person.
                    owner = db.execute("SELECT id FROM users WHERE email=? COLLATE NOCASE AND email_verified=1", (identity["email"],)).fetchone()
                    if owner:
                        db.execute("UPDATE users SET google_sub=? WHERE id=?", (identity["sub"], owner["id"]))
            if owner:
                session_cookie, _ = self.start_session(owner["id"])
                return self.redirect(back("google-ok"), clear + [session_cookie])
            # New person: they choose the name shown in the leaderboard before the account exists.
            pending = secrets.token_urlsafe(32)
            with database.connect() as db:
                db.execute("INSERT INTO oauth_states VALUES (?,?,?,?,?)", (hashlib.sha256(pending.encode()).hexdigest(), "signup", None,
                           json.dumps(identity), int(time.time()) + SIGNUP_SECONDS))
            return self.redirect(back("google-nombre"), clear + [self.plain_cookie(SIGNUP_COOKIE, pending, SIGNUP_SECONDS)])

        def cookie(self, token="", clear=False):
            return f"{COOKIE}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={0 if clear else SESSION_SECONDS}" + ("; Secure" if secure else "")

        def session_token(self):
            try:
                cookie = SimpleCookie(self.headers.get("Cookie", ""))
                return cookie[COOKIE].value if COOKIE in cookie else ""
            except Exception:
                return ""

        def session(self, required=True):
            token = self.session_token()
            with database.connect() as db:
                row = db.execute("""SELECT users.*, sessions.csrf FROM sessions JOIN users ON users.id=sessions.user_id
                  WHERE token_hash=? AND expires_at>?""", (hashlib.sha256(token.encode()).hexdigest(), int(time.time()))).fetchone() if token else None
            if required and not row:
                raise APIError(401, "Inicia sesión para guardar en tu cuenta.")
            return row

        def body(self):
            if self.headers.get_content_type() != "application/json":
                raise APIError(415, "Envía los datos como JSON.")
            try:
                size = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                raise APIError(400, "Solicitud no válida.")
            if not 0 < size <= MAX_BODY:
                raise APIError(413, "Solicitud demasiado grande o vacía.")
            try:
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError()
                return data
            except (ValueError, UnicodeDecodeError):
                raise APIError(400, "Datos JSON no válidos.")

        def favorites(self, data):
            ids = data.get("favorites")
            if not isinstance(ids, list) or len(ids) > len(fighter_ids) or any(not isinstance(i, str) or i not in fighter_ids for i in ids) or len(set(ids)) != len(ids):
                raise APIError(400, "La lista de luchadores no es válida.")
            return ids

        def robot_install(self, code, kind):
            """The robot program (browser or PC) with a new key inside; the account's earlier key of that kind stops
            working, the other kind's keeps working."""
            with database.connect() as db:
                found = db.execute("SELECT user_id, kind FROM robot_codes WHERE code_hash=? AND expires_at>?",
                                   (hashlib.sha256(code.encode()).hexdigest(), int(time.time()))).fetchone()
                db.execute("DELETE FROM robot_codes WHERE code_hash=?", (hashlib.sha256(code.encode()).hexdigest(),))
                if not found or found["kind"] != kind:
                    raise APIError(404, "El enlace del robot ha caducado. Vuelve a pulsar el botón en «Tu cuenta».")
                token = secrets.token_urlsafe(32)
                now = int(time.time())
                db.execute("DELETE FROM robot_old_tokens WHERE replaced_at<?", (now - 60 * 86400,))
                db.execute("""INSERT OR REPLACE INTO robot_old_tokens SELECT token_hash, user_id, kind, ? FROM robot_tokens
                    WHERE user_id=? AND kind=?""", (now, found["user_id"], kind))
                db.execute("DELETE FROM robot_tokens WHERE user_id=? AND kind=?", (found["user_id"], kind))
                db.execute("INSERT INTO robot_tokens (token_hash, user_id, created_at, kind) VALUES (?,?,?,?)",
                           (hashlib.sha256(token.encode()).hexdigest(), found["user_id"], int(time.time()), kind))
            payload = (robot_pc_script(current_origin(), token) if kind == "pc" else robot_script(current_origin(), token)).encode()
            self.send_response(200)
            if kind == "pc":
                self.send_header("Content-Type", "text/x-python; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="ufcinfo_robot.py"')
            else:
                self.send_header("Content-Type", "text/javascript; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def robot_owner(self):
            """The account and kind of the robot key in the request, or a 401 (unknown or replaced key)."""
            token = self.headers.get("X-UFCinfo-Robot", "")
            token_hash = hashlib.sha256(token.encode()).hexdigest()
            with database.connect() as db:
                owner = db.execute("""SELECT users.id, users.username, robot_tokens.kind FROM robot_tokens JOIN users
                    ON users.id=robot_tokens.user_id WHERE token_hash=?""", (token_hash,)).fetchone() if token else None
            if not owner and token:
                self.robot_old_key(token_hash)
            if not owner or owner["username"].lower() not in live_admins():
                raise APIError(401, "Clave del robot no válida. Vuelve a instalarlo desde Tu cuenta.")
            return {"token": token, "token_hash": token_hash, "user_id": owner["id"], "kind": owner["kind"]}

        def robot_old_key(self, token_hash):
            """A robot with a key replaced by a later download: noted (by the name it gives) for its account's panel."""
            with database.connect() as db:
                old = db.execute("SELECT user_id, kind FROM robot_old_tokens WHERE token_hash=?", (token_hash,)).fetchone()
            if not old:
                return
            try:
                data = self.body()
            except APIError:
                data = {}
            name = re.sub(r"[^\w .@()-]", "", str(data.get("robot") or "")).strip()[:40] or ("Navegador" if old["kind"] == "browser" else "PC")
            with database.connect() as db:
                db.execute("""INSERT INTO robot_rejected VALUES (?,?,?,?) ON CONFLICT(user_id, name) DO UPDATE SET
                    kind=excluded.kind, last_seen=excluded.last_seen""", (old["user_id"], name, old["kind"], int(time.time())))
            print("robot_old_key " + json.dumps({"kind": old["kind"]}), flush=True)

        def robot_name(self, owner, data):
            """The name the robot gives itself (its computer's, or the one in ufcinfo_robot_nombre.txt), or its kind.
            Two computers that give the same name (a copied folder with the name file) stay apart: the second one is
            shown as «name · its computer»."""
            name = re.sub(r"[^\w .@()-]", "", str(data.get("robot") or "")).strip()[:40]
            name = name or ("Navegador" if owner["kind"] == "browser" else "PC")
            machine = str(data.get("machine") or "")
            if not re.fullmatch(r"[0-9a-f]{16}", machine):
                return name   # Robots before version 5 do not say which computer they are.
            with database.connect() as db:
                mine = db.execute("SELECT name FROM robot_status WHERE user_id=? AND machine=? AND (name=? OR name LIKE ?)",
                                  (owner["user_id"], machine, name, name + " · %")).fetchone()
                if mine:
                    return mine["name"]
                taken = db.execute("SELECT machine FROM robot_status WHERE user_id=? AND name=?", (owner["user_id"], name)).fetchone()
            if not taken or taken["machine"] in (None, machine):
                return name
            computer = re.sub(r"[^\w .@()-]", "", str(data.get("computer") or "")).strip()[:30] or machine[:6]
            return f"{name} · {computer}"[:80]

        def robot_seen(self, owner, data, **fields):
            """Records that a robot is alive (and what it says it is doing)."""
            name = self.robot_name(owner, data)
            machine = str(data.get("machine") or "")
            if re.fullmatch(r"[0-9a-f]{16}", machine):
                fields = {**fields, "machine": machine}
            if owner["kind"] == "pc":
                fields = {**fields, "address": self.visitor_ip()}   # Shown only to the robot's owner, to reach the server.
            with database.connect() as db:
                db.execute("INSERT OR IGNORE INTO robot_beats VALUES (?,?,?)", (owner["user_id"], name, int(time.time()) // 300))
                db.execute("DELETE FROM robot_rejected WHERE user_id=? AND name=?", (owner["user_id"], re.sub(r" · .*$", "", name)))
                db.execute("""INSERT INTO robot_status (user_id, name, kind, token_hash, last_seen) VALUES (?,?,?,?,?)
                    ON CONFLICT(user_id, name) DO UPDATE SET kind=excluded.kind, token_hash=excluded.token_hash,
                    last_seen=excluded.last_seen""", (owner["user_id"], name, owner["kind"], owner["token_hash"], int(time.time())))
                for column, value in fields.items():   # Fixed column names from this file only.
                    db.execute(f"UPDATE robot_status SET {column}=? WHERE user_id=? AND name=?", (value, owner["user_id"], name))

        def robot_heartbeat(self):
            """A robot says it is alive, what it is doing and how its check of the next card went; the answer carries
            the latest PC robot version, so it knows when to update itself."""
            owner = self.robot_owner()
            data = self.body()
            fields = {"state": str(data.get("state") or "")[:20] or None, "detail": str(data.get("detail") or "")[:200] or None,
                      "event_id": str(data.get("event") or "")[:120] or None}
            if isinstance(data.get("version"), int) and 0 < data["version"] < 10_000:
                fields["version"] = data["version"]
            system = data.get("system")
            if isinstance(system, dict):
                # Only known, short values: numbers and the system/Python/Playwright names the robot reports.
                clean = {k: system[k] for k in ("memFree", "memTotal", "diskFree", "diskTotal", "uptime", "hostUptime",
                                                 "cpus", "load", "latency")
                         if isinstance(system.get(k), int) and not isinstance(system.get(k), bool) and 0 <= system[k] < 10**10}
                clean.update({k: str(system[k])[:60] for k in ("os", "python", "playwright", "service", "chromium") if system.get(k)})
                fields["system"] = json.dumps(clean)
                if "uptime" in clean:
                    fields["started_at"] = int(time.time()) - clean["uptime"]
            if isinstance(data.get("log"), list):
                fields["log"] = json.dumps([str(row)[:200] for row in data["log"][-15:]])
            check = data.get("check")
            if isinstance(check, dict):
                fields.update(check_ok=1 if check.get("ok") else 0, check_at=int(time.time()), check_detail=str(check.get("detail") or "")[:200] or None,
                              check_seconds=check["seconds"] if isinstance(check.get("seconds"), (int, float)) and 0 <= check["seconds"] < 1000 else None)
            name = self.robot_name(owner, data)
            with database.connect() as db:
                before = db.execute("SELECT version FROM robot_status WHERE user_id=? AND name=?", (owner["user_id"], name)).fetchone()
            self.robot_seen(owner, data, **fields)
            # In Render's logs, without keys or accounts: a robot that starts or updates, and each check it reports.
            if "version" in fields and (before is None or before["version"] != fields["version"]):
                print("robot_version " + json.dumps({"kind": owner["kind"], "version": fields["version"],
                                                     "previous": before["version"] if before else None}), flush=True)
            if isinstance(check, dict):
                print("robot_check " + json.dumps({"kind": owner["kind"], "ok": bool(check.get("ok"))}), flush=True)
            with database.connect() as db:
                row = db.execute("SELECT check_requested, check_at, restart_requested, started_at FROM robot_status WHERE user_id=? AND name=?",
                                 (owner["user_id"], name)).fetchone()
            # A check asked for in Tus robots and not done since: the answer tells the robot to do it now.
            pending = bool(row and row["check_requested"] and (row["check_at"] is None or row["check_at"] < row["check_requested"]))
            return self.json_response(200, {"ok": True, "version": ROBOT_PC_VERSION, "checkNow": pending, "restart": restart_pending(row)})

        def robot_check_now(self, row):
            """«Comprobar ahora»: every PC robot of the account checks the next card's page on its next contact."""
            with database.connect() as db:
                changed = db.execute("UPDATE robot_status SET check_requested=? WHERE user_id=? AND kind='pc'", (int(time.time()), row["id"])).rowcount
            if not changed:
                raise APIError(404, "No tienes robots de PC que hayan dado señales.")
            return self.json_response(200, self.robot_status(row))

        def robot_restart(self, row):
            """«Reiniciar»: that PC robot restarts on its next contact (every 5 minutes; after the card if one is on)."""
            name = str(self.body().get("name") or "")[:80]
            with database.connect() as db:
                changed = db.execute("UPDATE robot_status SET restart_requested=? WHERE user_id=? AND name=? AND kind='pc'",
                                     (int(time.time()), row["id"], name)).rowcount
            if not changed:
                raise APIError(404, "Ese robot no está en tu lista.")
            return self.json_response(200, self.robot_status(row))

        def robot_forget(self, row):
            """«Quitar de la lista»: a robot you no longer use (it comes back if it is still running)."""
            name = str(self.body().get("name") or "")[:80]
            with database.connect() as db:
                db.execute("DELETE FROM robot_status WHERE user_id=? AND name=?", (row["id"], name))
                db.execute("DELETE FROM robot_beats WHERE user_id=? AND name=?", (row["id"], name))
            return self.json_response(200, self.robot_status(row))

        def robot_update(self):
            """The latest PC robot, with the same key inside (the robot downloads it to update itself)."""
            owner = self.robot_owner()
            if owner["kind"] != "pc":
                raise APIError(404, "Solo el robot de PC se actualiza solo.")
            payload = robot_pc_script(current_origin(), owner["token"]).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/x-python; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def robot_status(self, row):
            """The account's robots for «Tu cuenta»: last contact, what they do, their check and whether their key
            is still the current one. Robots silent for 30 days are forgotten."""
            now = int(time.time())
            with database.connect() as db:
                db.execute("DELETE FROM robot_status WHERE user_id=? AND last_seen<?", (row["id"], now - 30 * 86400))
                current = {r["token_hash"] for r in db.execute("SELECT token_hash FROM robot_tokens WHERE user_id=?", (row["id"],))}
                robots = [dict(r) for r in db.execute("SELECT * FROM robot_status WHERE user_id=? ORDER BY last_seen DESC", (row["id"],))]
                db.execute("DELETE FROM robot_beats WHERE slot<?", (now // 300 - 8 * 288,))
                beats = {}
                for b in db.execute("SELECT name, slot FROM robot_beats WHERE user_id=? AND slot>=?", (row["id"], now // 300 - 7 * 288)):
                    beats.setdefault(b["name"], set()).add(b["slot"])
                db.execute("DELETE FROM robot_rejected WHERE last_seen<?", (now - 7 * 86400,))
                rejected = [{"name": r["name"], "kind": r["kind"], "lastSeen": r["last_seen"]} for r in
                            db.execute("SELECT * FROM robot_rejected WHERE user_id=? ORDER BY last_seen DESC, rowid DESC", (row["id"],))]
            return {"now": now, "latestVersion": ROBOT_PC_VERSION, "comparisons": self.robot_comparisons(),
                    "nextCard": self.robot_watch.card_state(row["id"]), "rejected": rejected, "robots": [{
                "name": r["name"], "kind": r["kind"], "version": r["version"], "state": r["state"], "detail": r["detail"],
                "event": r["event_id"], "lastSeen": r["last_seen"], "lastSent": r["last_sent"], "keyCurrent": r["token_hash"] in current,
                "check": None if r["check_at"] is None else {"ok": bool(r["check_ok"]), "at": r["check_at"], "detail": r["check_detail"]},
                "checkRequested": bool(r["check_requested"] and (r["check_at"] is None or r["check_at"] < r["check_requested"])),
                "restartRequested": restart_pending(r), "startedAt": r["started_at"],
                "system": json.loads(r["system"]) if r["system"] else None, "log": json.loads(r["log"]) if r["log"] else [],
                "address": r["address"], "checkSeconds": r["check_seconds"], "availability": robot_availability(beats.get(r["name"], set()), now),
            } for r in robots]}

        def robot_comparisons(self):
            """For each card completed in the last 14 days with robot results: how many agree with the official ones
            (winner or outcome, and round when both have it) and which do not."""
            comparisons = []
            for event in sorted(live_results.recent_completed(), key=lambda e: e["date"], reverse=True):
                with database.connect() as db:
                    marks = [dict(r) for r in db.execute("SELECT * FROM live_marks WHERE event_id=?", (event["id"],))]
                if not marks:
                    continue
                official = {bout_pair(b["red"], b["blue"]): b for b in event.get("bouts", [])}
                differences, matched = [], 0
                for mark in marks:
                    bout = official.get(mark["pair"])
                    robot = mark["winner"] or mark["outcome"] or "—"
                    truth = (bout.get("winner") or bout.get("outcome") or "—") if bout else "No está en la cartelera oficial"
                    same = bool(bout) and bout_pair(robot, robot) == bout_pair(truth, truth) and (
                        not mark["round"] or not bout.get("round") or str(mark["round"]) == str(bout.get("round")))
                    if same:
                        matched += 1
                    else:
                        differences.append({"red": mark["red"], "blue": mark["blue"],
                            "robot": robot + (f" (R{mark['round']})" if mark["round"] else ""),
                            "official": truth + (f" (R{bout['round']})" if bout and bout.get("round") else "")})
                comparisons.append({"event": event["id"], "title": event.get("title"), "subtitle": event.get("subtitle"),
                                    "total": len(marks), "matched": matched, "differences": differences})
            return comparisons

        def robot_results(self):
            """Results the robot reads on UFC.com during a card (one row per bout, replaced as it changes)."""
            owner = self.robot_owner()
            data = self.body()
            event = live_results.live_event(str(data.get("event", "")))
            if not event:
                raise APIError(404, "Esta velada no está en directo.")
            results = data.get("results")
            if not isinstance(results, list) or len(results) > 40:
                raise APIError(400, "Resultados no válidos.")
            saved = 0
            with database.connect() as db:
                for item in results:
                    if not isinstance(item, dict):
                        continue
                    bout = next((b for b in event.get("bouts", []) if bout_pair(b["red"], b["blue"]) == bout_pair(item.get("red", ""), item.get("blue", ""))), None)
                    winner = item.get("winner")
                    outcome = item.get("outcome")
                    method = str(item.get("method") or "")[:60] or None
                    round_ = str(item.get("round") or "") or None
                    time_ = str(item.get("time") or "") or None
                    if not bout or (round_ and round_ not in {"1", "2", "3", "4", "5"}) or (time_ and not re.fullmatch(r"\d{1,2}:\d{2}", time_)):
                        continue
                    if winner is not None and bout_pair(winner, winner) not in (bout_pair(bout["red"], bout["red"]), bout_pair(bout["blue"], bout["blue"])):
                        continue
                    if winner is None and outcome not in ("draw", "nc"):
                        continue
                    pair = bout_pair(bout["red"], bout["blue"])
                    db.execute("INSERT OR REPLACE INTO live_marks VALUES (?,?,?,?,?,?,?,?,?,?)", (
                        event["id"], pair, bout["red"], bout["blue"],
                        (bout["red"] if bout_pair(winner, winner) == bout_pair(bout["red"], bout["red"]) else bout["blue"]) if winner else None,
                        LIVE_OUTCOMES.get(outcome) if not winner else None, method, round_, int(time.time()), "robot"))
                    saved += 1
            fields = {"last_sent": int(time.time()), "event_id": event["id"]}
            if owner["kind"] == "browser":
                fields.update(state="siguiendo", detail=None)
            self.robot_seen(owner, data, **fields)
            return self.json_response(200, {"saved": saved, **self.live_payload(event["id"])})

        def live_payload(self, event_id, official=True):
            """Results of a live card: the robot's, then UFC.com's for the other bouts (never an error for
            visitors: if UFC.com does not answer, only the robot's are given)."""
            with database.connect() as db:
                marks = [dict(r) for r in db.execute("SELECT * FROM live_marks WHERE event_id=?", (event_id,))]
            try:
                official = (live_results.results(event_id) or {}).get("results", []) if official else []
            except (OSError, ValueError):
                official = []
            marked = {m["pair"] for m in marks}
            results = [{"red": m["red"], "blue": m["blue"], "winner": m["winner"], "outcome": m["outcome"], "method": m["method"],
                        "round": m["round"], "time": None, "source": "manual"} for m in marks]
            results += [{**r, "source": "ufc"} for r in official if bout_pair(r["red"], r["blue"]) not in marked]
            return {"event": event_id, "checkedAt": datetime.now().astimezone().isoformat(), "results": results}

        def user_response(self, row):
            keys = row.keys() if hasattr(row, "keys") else row
            account = {"id": row["id"], "username": row["username"], "google": bool(row["google_sub"]) if "google_sub" in keys else False,
                       "hasPassword": bool(row["has_password"]) if "has_password" in keys else True,
                       "email": row["email"] if "email" in keys and row["email"] and row["email_verified"] else None}
            account["liveAdmin"] = row["username"].lower() in live_admins()
            account["siteOwner"] = admin.is_owner(row)
            return {"user": account, "csrf": row["csrf"],
                    "favorites": json.loads(row["favorites"]), "revision": row["revision"], "updatedAt": row["updated_at"]}

        def visitor_ip(self):
            return client_address(self.client_address[0], self.headers.get("CF-Connecting-IP"))

        def verify_origin(self):
            if self.headers.get("Host") not in hosts_now():
                raise APIError(403, "Origen no permitido.")
            if self.command != "GET" and self.headers.get("Origin") not in origins_now():
                raise APIError(403, "Origen no permitido.")
            if self.headers.get("Sec-Fetch-Site") == "cross-site":
                raise APIError(403, "Origen no permitido.")

        def handle_api(self):
            try:
                path = urlsplit(self.path).path
                if self.command == "GET" and path == "/api/health":
                    return self.json_response(200, {"ok": True})
                if self.command == "GET" and path == "/api/health/full":
                    # Liveness stays minimal for Render; this one is for the external uptime monitor.
                    ok, checks = database.health()
                    return self.json_response(200 if ok else 503, {"ok": ok, **checks})
                if self.command == "GET" and path == "/api/health/robot":
                    # For .github/workflows/robot-watch.yml: is a results robot connected during a card? No account details.
                    return self.json_response(200, self.robot_watch.public_state())
                if self.command == "GET" and path == "/api/admin/backup":
                    # Only for the backup workflow; disabled unless the server has a token.
                    expected = os.environ.get("OCTAGON_BACKUP_TOKEN", "")
                    supplied = self.headers.get("Authorization", "").removeprefix("Bearer ")
                    if len(expected) < 32 or not hmac.compare_digest(supplied.encode(), expected.encode()):
                        raise APIError(404, "Ruta no disponible.")
                    payload = database.backup_bytes()
                    admin.note("backup_download")   # The panel shows when GitHub last took its copy.
                    self.send_response(200)
                    self.send_header("Content-Type", "application/vnd.sqlite3")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    return self.wfile.write(payload)
                if self.command == "GET" and path in {"/api/auth/google/start", "/api/auth/google/callback"}:
                    return self.google_route(path)
                # The live results robot runs on UFC.com in the administrator's browser: it is authenticated by its
                # own key (not the session), so these two routes come before the same-origin checks.
                install = re.fullmatch(r"/api/robot/install/([\w-]{20,80})/(ufcinfo-robot\.user\.js|ufcinfo_robot\.py)", path)
                if self.command == "GET" and install:
                    return self.robot_install(install[1], "pc" if install[2].endswith(".py") else "browser")
                if self.command == "POST" and path == "/api/robot/live-results":
                    return self.robot_results()
                if self.command == "POST" and path == "/api/robot/heartbeat":
                    return self.robot_heartbeat()
                if self.command == "GET" and path == "/api/robot/update":
                    return self.robot_update()
                self.verify_origin()
                if path.startswith("/api/admin/"):
                    # Owner's control panel (/admin). Anyone else gets the same answer as for an unknown address.
                    row = self.session(False)
                    if not admin.is_owner(row):
                        raise APIError(404, "Ruta no disponible.")
                    if self.command == "GET" and path == "/api/admin/overview":
                        return self.json_response(200, admin.overview(row, os.environ.get("RENDER_GIT_COMMIT")))
                    if self.command == "POST" and path == "/api/admin/errors/clear":
                        if not hmac.compare_digest(self.headers.get("X-Octagon-CSRF", ""), row["csrf"]):
                            raise APIError(403, "Sesión no válida. Vuelve a cargar la página.")
                        key = self.body().get("key")
                        admin.clear_errors(key if isinstance(key, str) and re.fullmatch(r"[0-9a-f]{24}", key) else None)
                        return self.json_response(200, {"ok": True})
                    raise APIError(404, "Ruta no disponible.")
                if self.command == "POST" and path == "/api/visit":
                    # Anonymous page views for the owner's panel: no cookie is set and no address is stored.
                    address = self.visitor_ip()
                    data = self.body()
                    if isinstance(data, dict) and accept_visit(address) and not admin.is_owner(self.session(False)):
                        try:
                            admin.record_visit(data, address, self.headers.get("User-Agent", ""))
                        except sqlite3.Error:
                            pass
                    return self.json_response(202, {"ok": True})
                if self.command == "POST" and path == "/api/client-errors":
                    data = self.body()
                    if accept_client_error(self.visitor_ip()):
                        fields = {key: str(data.get(key, ""))[:limit] for key, limit in
                                  (("message", 300), ("source", 200), ("view", 40), ("browser", 160))}
                        for key in ("line", "column"):
                            fields[key] = data.get(key) if isinstance(data.get(key), int) and 0 <= data[key] < 10_000_000 else None
                        # One JSON line per error, without cookies, IP addresses or request bodies.
                        print("client_error " + json.dumps(fields, ensure_ascii=False), flush=True)
                        try:
                            admin.record_error(fields)   # Shown in the owner's panel (/admin).
                        except sqlite3.Error:
                            pass
                    return self.json_response(202, {"ok": True})
                if self.command == "GET" and path == "/api/live-results":
                    # Results of a card while it is being fought: those sent by the robot first, then those UFC.com
                    # already shows to the server (live_results.py, read at most every two minutes). Public.
                    event_id = parse_qs(urlsplit(self.path).query).get("event", [""])[0]
                    if not re.fullmatch(r"[a-z0-9-]{3,120}", event_id):
                        raise APIError(400, "Velada no válida.")
                    if live_results.live_event(event_id):
                        return self.json_response(200, self.live_payload(event_id))
                    # The card's day is over but the official results have not arrived: the robot's, as provisional.
                    if live_results.provisional_event(event_id):
                        return self.json_response(200, {**self.live_payload(event_id, official=False), "provisional": True})
                    raise APIError(404, "Esta velada no está en directo.")
                if self.command == "GET" and path == "/api/recent-videos":
                    # Eurosport summaries of the last card found by the server since the daily video search (public).
                    return self.json_response(200, {"schemaVersion": 1, "videos": recent_summaries.videos()})
                if self.command == "GET" and path == "/api/robot/status":
                    # «Tus robots» in Tu cuenta (LIVE_ADMINS accounts only).
                    row = self.session(True)
                    if row["username"].lower() not in live_admins():
                        raise APIError(403, "Tu cuenta no puede usar el robot.")
                    return self.json_response(200, self.robot_status(row))
                if self.command == "POST" and path in {"/api/robot/restart", "/api/robot/forget"}:
                    row = self.session(True)
                    if not hmac.compare_digest(self.headers.get("X-Octagon-CSRF", ""), row["csrf"]):
                        raise APIError(403, "Sesión no válida. Vuelve a cargar la página.")
                    if row["username"].lower() not in live_admins():
                        raise APIError(403, "Tu cuenta no puede usar el robot.")
                    return self.robot_restart(row) if path.endswith("restart") else self.robot_forget(row)
                if self.command == "POST" and path == "/api/robot/check-now":
                    row = self.session(True)
                    if not hmac.compare_digest(self.headers.get("X-Octagon-CSRF", ""), row["csrf"]):
                        raise APIError(403, "Sesión no válida. Vuelve a cargar la página.")
                    if row["username"].lower() not in live_admins():
                        raise APIError(403, "Tu cuenta no puede usar el robot.")
                    return self.robot_check_now(row)
                if self.command == "POST" and path == "/api/robot/test-email":
                    # «Enviarme un correo de prueba» in Tus robots: the same way the robot and post-card warnings go out.
                    row = self.session(True)
                    if not hmac.compare_digest(self.headers.get("X-Octagon-CSRF", ""), row["csrf"]):
                        raise APIError(403, "Sesión no válida. Vuelve a cargar la página.")
                    if row["username"].lower() not in live_admins():
                        raise APIError(403, "Tu cuenta no puede usar el robot.")
                    if not row["email"] or not row["email_verified"]:
                        raise APIError(400, "Tu cuenta no tiene un correo confirmado: añádelo y confírmalo arriba para recibir los avisos.")
                    with test_email_lock:
                        if time.time() - test_email_sent.get(row["id"], 0) < 60:
                            raise APIError(429, "Ya se ha enviado uno hace menos de un minuto.")
                        test_email_sent[row["id"]] = time.time()
                    try:
                        send_notice(row["email"], "CageInfo: correo de prueba de los avisos",
                                    f"Hola, {row['username']}:\n\nSi lees esto, te llegarán los avisos de CageInfo: ningún robot conectado "
                                    "antes de una velada y datos que falten después (resultados, Pick'em, récords o resúmenes).")
                    except (OSError, smtplib.SMTPException) as error:
                        print(f"Test notice not sent: {type(error).__name__}", flush=True)
                        raise APIError(502, "No se pudo enviar el correo. Inténtalo más tarde.")
                    return self.json_response(200, {"ok": True, "to": row["email"]})
                if self.command == "POST" and path == "/api/robot/install":
                    # «Instalar robot» in Tu cuenta: a link, valid ten minutes and only once, to the robot with a new key.
                    row = self.session(True)
                    if not hmac.compare_digest(self.headers.get("X-Octagon-CSRF", ""), row["csrf"]):
                        raise APIError(403, "Sesión no válida. Vuelve a cargar la página.")
                    if row["username"].lower() not in live_admins():
                        raise APIError(403, "Tu cuenta no puede usar el robot.")
                    kind = "pc" if (self.body() if self.headers.get("Content-Length", "0") != "0" else {}).get("kind") == "pc" else "browser"
                    code = secrets.token_urlsafe(32)
                    with database.connect() as db:
                        db.execute("DELETE FROM robot_codes WHERE expires_at<?", (int(time.time()),))
                        db.execute("INSERT INTO robot_codes (code_hash, user_id, expires_at, kind) VALUES (?,?,?,?)",
                                   (hashlib.sha256(code.encode()).hexdigest(), row["id"], int(time.time()) + 600, kind))
                    name = "ufcinfo_robot.py" if kind == "pc" else "ufcinfo-robot.user.js"
                    return self.json_response(200, {"url": f"{current_origin()}/api/robot/install/{code}/{name}"})
                if self.command == "GET" and path == "/api/pickem/state":
                    row = self.session(False)
                    return self.json_response(200, competition.state(row["id"] if row else None))
                if self.command == "GET" and path == "/api/pickem/ranking":
                    query = parse_qs(urlsplit(self.path).query)
                    scope = query.get("scope", ["all"])[0]
                    try:
                        page = int(query.get("page", ["1"])[0])
                        if not 1 <= page <= 100000: raise ValueError()
                    except ValueError:
                        raise APIError(400, "Página no válida.")
                    row = self.session(False)
                    return self.json_response(200, competition.leaderboard(scope, page, row["id"] if row else None))
                if self.command == "PUT" and path == "/api/me/pickem":
                    row = self.session()
                    if not hmac.compare_digest(self.headers.get("X-Octagon-CSRF", ""), row["csrf"]):
                        raise APIError(403, "La sesión no pudo validar la solicitud.")
                    return self.json_response(200, competition.save(row["id"], self.body()))
                if self.command == "GET" and path == "/api/auth/session":
                    row = self.session(False)
                    return self.json_response(200, {**(self.user_response(row) if row else {"user": None}), "googleEnabled": bool(google_settings()), "mailEnabled": bool(mail_settings())})
                if self.command == "POST" and path == "/api/me/email":
                    # Add or change the account's email: it only counts once the link sent to it is opened.
                    row = self.session()
                    if not hmac.compare_digest(self.headers.get("X-Octagon-CSRF", ""), row["csrf"]):
                        raise APIError(403, "La sesión no pudo validar la solicitud.")
                    data = self.body()
                    email = (data.get("email") or "").strip().lower() if isinstance(data.get("email"), str) else ""
                    if not mail_settings():
                        raise APIError(503, "El envío de emails todavía no está disponible.")
                    if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
                        raise APIError(400, "Escribe un email válido.")
                    database.rate_limit(self.visitor_ip(), "email:" + row["id"])
                    with database.connect() as db:
                        taken = db.execute("SELECT id FROM users WHERE email=? COLLATE NOCASE AND email_verified=1 AND id!=?", (email, row["id"])).fetchone()
                    if taken:
                        raise APIError(409, "Ese email ya está confirmado en otra cuenta.")
                    self.send_link(row, "verify", email, data.get("language"))
                    return self.json_response(200, {"sent": True, "email": email})
                if self.command == "POST" and path == "/api/auth/email/verify":
                    data = self.body()
                    token = self.take_token(data.get("token"), "verify")
                    with database.connect() as db:
                        taken = db.execute("SELECT id FROM users WHERE email=? COLLATE NOCASE AND email_verified=1 AND id!=?", (token["email"], token["user_id"])).fetchone()
                        if taken:
                            raise APIError(409, "Ese email ya está confirmado en otra cuenta.")
                        db.execute("UPDATE users SET email=?, email_verified=1 WHERE id=?", (token["email"], token["user_id"]))
                    return self.json_response(200, {"verified": True, "email": token["email"]})
                if self.command == "POST" and path == "/api/auth/password/forgot":
                    # Same answer whether or not the account exists, so nobody can probe usernames or emails.
                    data = self.body()
                    login = (data.get("login") or "").strip().lower() if isinstance(data.get("login"), str) else ""
                    if not mail_settings():
                        raise APIError(503, "El envío de emails todavía no está disponible.")
                    if not login or len(login) > 254:
                        raise APIError(400, "Escribe tu nombre de usuario o tu email.")
                    database.rate_limit(self.visitor_ip(), "reset:" + login)
                    with database.connect() as db:
                        account = db.execute("""SELECT * FROM users WHERE email_verified=1 AND email IS NOT NULL
                                                AND (username=? COLLATE NOCASE OR email=? COLLATE NOCASE)""", (login, login)).fetchone()
                    if account:
                        self.send_link(account, "reset", account["email"], data.get("language"), background=True)
                    return self.json_response(200, {"sent": True})
                if self.command == "POST" and path == "/api/auth/password/reset":
                    data = self.body()
                    password = data.get("password")
                    if not isinstance(password, str) or len(password) < 12 or len(password) > 256:
                        raise APIError(400, "La contraseña debe tener al menos 12 caracteres.")
                    token = self.take_token(data.get("token"), "reset")
                    salt = secrets.token_bytes(16)
                    if not password_slots.acquire(blocking=False):
                        raise APIError(503, "El servidor está ocupado. Inténtalo de nuevo.")
                    try:
                        hashed = password_hash(password, salt)
                    finally:
                        password_slots.release()
                    with database.connect() as db:
                        # New password: every other session and pending reset link of the account stops working.
                        db.execute("UPDATE users SET salt=?, password=?, has_password=1 WHERE id=?", (salt, hashed, token["user_id"]))
                        db.execute("DELETE FROM sessions WHERE user_id=?", (token["user_id"],))
                        db.execute("DELETE FROM email_tokens WHERE user_id=? AND purpose='reset'", (token["user_id"],))
                    session_cookie, csrf = self.start_session(token["user_id"])
                    with database.connect() as db:
                        account = dict(db.execute("SELECT * FROM users WHERE id=?", (token["user_id"],)).fetchone())
                    account["csrf"] = csrf
                    return self.json_response(200, self.user_response(account), session_cookie)
                if self.command == "GET" and path == "/api/auth/google/pending":
                    value = self.read_cookie(SIGNUP_COOKIE)
                    with database.connect() as db:
                        row = db.execute("SELECT payload FROM oauth_states WHERE state_hash=? AND purpose='signup' AND expires_at>?",
                                         (hashlib.sha256(value.encode()).hexdigest(), int(time.time()))).fetchone() if value else None
                    if not row:
                        raise APIError(404, "El acceso con Google ha caducado. Vuelve a intentarlo.")
                    identity = json.loads(row["payload"])
                    return self.json_response(200, {"email": identity["email"], "suggested": suggested_username(identity["email"], identity.get("name", ""))})
                if self.command == "POST" and path == "/api/auth/google/complete":
                    data = self.body()
                    username = data.get("username")
                    if not isinstance(username, str) or not re.fullmatch(r"[a-z0-9_\-]{3,24}", username.strip().lower()):
                        raise APIError(400, "El nombre de usuario debe tener entre 3 y 24 caracteres: letras, números, guiones o guiones bajos.")
                    username = username.strip().lower()
                    database.rate_limit(self.visitor_ip(), username)
                    value = self.read_cookie(SIGNUP_COOKIE)
                    with database.connect() as db:
                        row = db.execute("SELECT payload FROM oauth_states WHERE state_hash=? AND purpose='signup' AND expires_at>?",
                                         (hashlib.sha256(value.encode()).hexdigest(), int(time.time()))).fetchone() if value else None
                    if not row:
                        raise APIError(404, "El acceso con Google ha caducado. Vuelve a intentarlo.")
                    identity = json.loads(row["payload"])
                    initial = self.favorites({"favorites": data.get("favorites", [])})
                    user_id = str(uuid.uuid4())
                    try:
                        with database.connect() as db:
                            # No password of its own: an unusable random one keeps the table's constraints.
                            db.execute("""INSERT INTO users (id,username,salt,password,favorites,updated_at,email,email_verified,google_sub,has_password,created_at)
                                          VALUES (?,?,?,?,?,?,?,1,?,0,?)""", (user_id, username, secrets.token_bytes(16), secrets.token_bytes(64),
                                          json.dumps(initial), int(time.time()), identity["email"], identity["sub"], int(time.time())))
                    except sqlite3.IntegrityError as error:
                        if "google" in str(error):
                            raise APIError(409, "Esta cuenta de Google ya tiene una cuenta en CageInfo. Inicia sesión con Google.")
                        raise APIError(409, "Este nombre de usuario ya está registrado. Elige otro.")
                    self.take_state(value, {"signup"})
                    session_cookie, csrf = self.start_session(user_id)
                    with database.connect() as db:
                        account = dict(db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone())
                    account["csrf"] = csrf
                    return self.json_response(201, self.user_response(account), [session_cookie, self.plain_cookie(SIGNUP_COOKIE)])
                if self.command == "GET" and path == "/api/me/following":
                    return self.json_response(200, self.user_response(self.session()))
                if self.command == "POST" and path in {"/api/auth/register", "/api/auth/login"}:
                    data = self.body()
                    username, password = data.get("username"), data.get("password")
                    if not isinstance(username, str) or not isinstance(password, str):
                        raise APIError(400, "Introduce nombre de usuario y contraseña.")
                    username = username.strip().lower()
                    registering = path.endswith("register")
                    # Existing email accounts retain their original identifier for login.
                    if len(password) > 256 or not username or len(username) > 254:
                        raise APIError(400, "Nombre de usuario o contraseña no válidos.")
                    if registering and not re.fullmatch(r"[a-z0-9_\-]{3,24}", username):
                        raise APIError(400, "El nombre de usuario debe tener entre 3 y 24 caracteres: letras, números, guiones o guiones bajos.")
                    if registering and len(password) < 12:
                        raise APIError(400, "La contraseña debe tener al menos 12 caracteres.")
                    initial = self.favorites({"favorites": data.get("favorites", [])}) if registering else []
                    database.rate_limit(self.visitor_ip(), username)
                    if not password_slots.acquire(blocking=False):
                        raise APIError(503, "El servidor está ocupado. Inténtalo de nuevo.")
                    try:
                        with database.connect() as db:
                            existing = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
                        salt = existing["salt"] if existing and not registering else secrets.token_bytes(16)
                        hashed = password_hash(password, salt)
                        if registering:
                            user_id = str(uuid.uuid4())
                            try:
                                with database.connect() as db:
                                    db.execute("INSERT INTO users (id,username,salt,password,favorites,updated_at,created_at) VALUES (?,?,?,?,?,?,?)", (user_id,username,salt,hashed,json.dumps(initial),int(time.time()),int(time.time())))
                            except sqlite3.IntegrityError:
                                raise APIError(409, "Este nombre de usuario ya está registrado. Elige otro o inicia sesión.")
                        else:
                            if existing and not existing["has_password"]:
                                raise APIError(401, "Esta cuenta se creó con Google. Usa «Continuar con Google».")
                            if not existing or not hmac.compare_digest(hashed, existing["password"]):
                                raise APIError(401, "Nombre de usuario o contraseña incorrectos.")
                            user_id = existing["id"]
                    finally:
                        password_slots.release()
                    session_cookie, csrf = self.start_session(user_id)
                    with database.connect() as db:
                        row = dict(db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone())
                        row["csrf"] = csrf
                    return self.json_response(201 if registering else 200, self.user_response(row), session_cookie)
                if self.command == "GET" and path == "/api/me/export":
                    # Right of access: everything the server keeps about the account, as a JSON download.
                    row = self.session()
                    with database.connect() as db:
                        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                        alias = db.execute("SELECT alias FROM pickem_profiles WHERE user_id=?", (row["id"],)).fetchone() if "pickem_profiles" in tables else None
                        entries = [{"event": e["event_id"], "picks": json.loads(e["picks"]), "updatedAt": e["updated_at"]}
                                   for e in db.execute("SELECT * FROM pickem_entries WHERE user_id=? ORDER BY updated_at", (row["id"],))] if "pickem_entries" in tables else []
                    payload = json.dumps({"exportedAt": int(time.time()), "account": {"username": row["username"], "updatedAt": row["updated_at"], "email": row["email"],
                                                      "emailVerified": bool(row["email_verified"]), "googleLinked": bool(row["google_sub"])},
                                          "following": json.loads(row["favorites"]), "pickem": {"alias": alias[0] if alias else None, "entries": entries},
                                          "note": "Las contraseñas se guardan solo como huella cifrada (scrypt) y no se pueden recuperar."},
                                         ensure_ascii=False, indent=2).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Content-Disposition", 'attachment; filename="ufcinfo-mis-datos.json"')
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    return self.wfile.write(payload)
                if self.command == "POST" and path == "/api/me/delete":
                    # Right to erasure: the password confirms the request; everything linked to the account goes.
                    row = self.session()
                    if not hmac.compare_digest(self.headers.get("X-Octagon-CSRF", ""), row["csrf"]):
                        raise APIError(403, "La sesión no pudo validar la solicitud.")
                    data = self.body()
                    password = data.get("password")
                    if not row["has_password"]:
                        if data.get("confirm") != row["username"]:
                            raise APIError(400, "Escribe tu nombre de usuario para confirmar.")
                        password = None
                    elif not isinstance(password, str) or not password or len(password) > 256:
                        raise APIError(400, "Escribe tu contraseña para confirmar.")
                    database.rate_limit(self.visitor_ip(), row["username"])
                    if password is not None:
                        if not password_slots.acquire(blocking=False):
                            raise APIError(503, "El servidor está ocupado. Inténtalo de nuevo.")
                        try:
                            with database.connect() as db:
                                account = db.execute("SELECT salt,password FROM users WHERE id=?", (row["id"],)).fetchone()
                            if not account or not hmac.compare_digest(password_hash(password, account["salt"]), account["password"]):
                                raise APIError(401, "La contraseña no es correcta.")
                        finally:
                            password_slots.release()
                    with database.connect() as db:
                        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                        for table in ("pickem_entries", "pickem_profiles", "robot_status", "robot_tokens", "robot_codes",
                                      "robot_old_tokens", "robot_rejected", "robot_alerts", "robot_beats"):
                            if table in tables:
                                db.execute(f"DELETE FROM {table} WHERE user_id=?", (row["id"],))
                        db.execute("DELETE FROM sessions WHERE user_id=?", (row["id"],))
                        db.execute("DELETE FROM email_tokens WHERE user_id=?", (row["id"],))
                        db.execute("DELETE FROM users WHERE id=?", (row["id"],))
                    return self.json_response(200, {"user": None, "deleted": True}, self.cookie(clear=True))
                if (self.command, path) in {("POST", "/api/auth/logout"), ("PUT", "/api/me/following")}:
                    row = self.session()
                    if not hmac.compare_digest(self.headers.get("X-Octagon-CSRF", ""), row["csrf"]):
                        raise APIError(403, "La sesión no pudo validar la solicitud.")
                    data = self.body()
                    if path.endswith("logout"):
                        with database.connect() as db:
                            db.execute("DELETE FROM sessions WHERE token_hash=?", (hashlib.sha256(self.session_token().encode()).hexdigest(),))
                        return self.json_response(200, {"user": None}, self.cookie(clear=True))
                    favorites = self.favorites(data)
                    revision = data.get("revision")
                    if type(revision) is not int or revision < 0:
                        raise APIError(400, "Versión de seguimiento no válida.")
                    with database.connect() as db:
                        cursor = db.execute("UPDATE users SET favorites=?,revision=revision+1,updated_at=? WHERE id=? AND revision=?", (json.dumps(favorites),int(time.time()),row["id"],revision))
                        latest = dict(db.execute("SELECT * FROM users WHERE id=?", (row["id"],)).fetchone())
                        latest["csrf"] = row["csrf"]
                    if cursor.rowcount != 1:
                        raise APIError(409, "Hay cambios desde otro dispositivo.", **self.user_response(latest))
                    return self.json_response(200, self.user_response(latest))
                raise APIError(404, "Ruta no disponible.")
            except (APIError, PickemError) as error:
                self.json_response(error.status, error.body)
            except (sqlite3.Error, OSError, ValueError):
                self.json_response(500, {"error": "No se pudieron guardar los datos. Inténtalo de nuevo."})

        def do_GET(self):
            if urlsplit(self.path).path.startswith("/api/"):
                return self.handle_api()
            path = unquote(urlsplit(self.path).path)
            host = re.sub(r":\d+$", "", (self.headers.get("Host") or "").lower())
            if launched():
                # Launch: pages of the old address and of www move for good to the new domain, same path and query.
                new = launch_origin()
                if host != urlsplit(new).hostname and (host == urlsplit(configured_origin).hostname or host == "www." + urlsplit(new).hostname):
                    return self.moved(new + self.path)
            soon = host in coming_soon_hosts() and not launched()
            if soon and not path.startswith("/assets/"):
                return self.coming_soon()
            if self.headers.get("Host") not in hosts_now() and not soon:
                return self.send_error(403)
            if path == '/ads.txt':
                client = publisher_id(ROOT)
                if not client:
                    return self.send_error(404)
                payload = ads_txt(client).encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type', 'text/plain; charset=utf-8')
                self.send_header('Cache-Control', 'no-cache')
                self.send_header('Content-Length', str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            share = re.fullmatch(r"/(luchadores|carteleras|rankings)/([a-z0-9-]{1,120})/?", path)
            if share:
                # Shareable fighter or event address: the app opens that profile or card,
                # and the page carries its own title, description and photo for previews.
                section = {"luchadores": "fighters", "carteleras": "events", "rankings": "rankings"}[share[1]]
                entry = share_index().get(section, {}).get(share[2])
                if not entry:
                    return self.send_error(404)
                # Links shared from the English or Catalan site carry ?lang=en|ca: the preview speaks that language.
                lang = parse_qs(urlsplit(self.path).query).get("lang", [""])[0]
                lang = lang if lang in ("en", "ca") and isinstance(entry.get(lang), dict) else "es"
                if lang != "es":
                    entry = {**entry, **entry[lang]}
                home = current_origin().rstrip("/") + "/"
                payload = self.index_page(home, f"{home}{share[1]}/{share[2]}", entry, lang).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Vary", "Accept-Encoding")
                if accepts_gzip(self.headers.get("Accept-Encoding")):
                    payload = gzip.compress(payload, compresslevel=6, mtime=0)
                    self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(payload)
                return
            if path in {"/admin", "/admin/"}:
                # The page holds no data: /api/admin/overview answers only to the owner's session.
                payload = (ROOT / "admin.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("X-Robots-Tag", "noindex, nofollow")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            if path in {"/privacidad", "/privacy"}:
                # Owner and contact come from Render's settings (PRIVACY_OWNER, PRIVACY_CONTACT), not from the repository.
                owner = os.environ.get("PRIVACY_OWNER", "").strip() or "Pendiente de indicar"
                contact = os.environ.get("PRIVACY_CONTACT", "").strip()
                if not re.fullmatch(r"[^@\s<>\"']+@[^@\s<>\"']+\.[a-z]{2,}", contact, re.I):
                    contact = ""
                body = (ROOT / "privacy.html").read_text().replace("{{OWNER}}", escape(owner))
                body = body.replace('<a href="mailto:{{CONTACT}}">{{CONTACT}}</a>', f'<a href="mailto:{escape(contact, quote=True)}">{escape(contact)}</a>' if contact else "pendiente de indicar")
                payload = body.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            if path in {"/", "/index.html", "/robots.txt", "/sitemap.xml"}:
                home = current_origin().rstrip("/") + "/"
                if path == "/robots.txt":
                    body = f"User-agent: *\nAllow: /\nDisallow: /api/\nDisallow: /admin\nSitemap: {home}sitemap.xml\n"
                    if os.environ.get("OCTAGON_PREVIEW"):
                        body = "User-agent: *\nDisallow: /\n"
                    content_type = "text/plain; charset=utf-8"
                elif path == "/sitemap.xml":
                    body = '<?xml version="1.0" encoding="UTF-8"?>\n' + '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{escape(home + page)}</loc></url>" for page in ["", "privacidad", *share_pages()]) + "</urlset>\n"
                    content_type = "application/xml; charset=utf-8"
                else:
                    body = self.index_page(home, home)
                    metadata = ''
                    verification = os.environ.get("GOOGLE_SITE_VERIFICATION", "")
                    if verification:
                        metadata += f'\n<meta name="google-site-verification" content="{escape(verification, quote=True)}" />'
                    client = publisher_id(ROOT)
                    if client:
                        metadata += f'\n<meta name="google-adsense-account" content="{client}" />'
                    body = body.replace("</head>", metadata + "\n</head>", 1)
                    content_type = "text/html; charset=utf-8"
                payload = body.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Vary", "Accept-Encoding")
                if accepts_gzip(self.headers.get("Accept-Encoding")):
                    payload = gzip.compress(payload, compresslevel=6, mtime=0)
                    self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(payload)
                return
            # Publish only website assets, never database, source, hidden files or listings.
            relative = Path(path.lstrip("/"))
            target = (ROOT / relative).resolve()
            if ".." in relative.parts or any(part.startswith(".") for part in relative.parts) or not target.is_relative_to(ROOT):
                return self.send_error(404)
            if path not in {"/", "/index.html"} and not (path.startswith("/assets/") and target.is_file()):
                return self.send_error(404)
            if target.suffix.lower() in COMPRESSIBLE and accepts_gzip(self.headers.get("Accept-Encoding")):
                try:
                    payload, etag = compressed_file(target)
                except OSError:
                    return self.send_error(404)
                return self.send_asset(target, payload, etag, "Accept-Encoding", encoding="gzip")
            # Photos have a lighter WebP copy (scripts/optimize-images.py) for browsers that accept it.
            webp = target.with_suffix(".webp")
            if target.suffix.lower() in {".png", ".jpg", ".jpeg"} and "image/webp" in self.headers.get("Accept", "") and webp.is_file() and "/brand/" not in path:
                try:
                    stat = webp.stat()
                    payload = webp.read_bytes()
                except OSError:
                    return super().do_GET()
                return self.send_asset(webp, payload, f'W/"{stat.st_mtime_ns:x}-{stat.st_size:x}"', "Accept")
            if target.suffix.lower() in {".png", ".jpg", ".jpeg"}:
                self.vary = "Accept"
            return super().do_GET()

        def moved(self, location):
            self.send_response(301)
            self.send_header("Location", location)
            self.send_header("Cache-Control", "max-age=3600")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def coming_soon(self):
            # The new domain shows a "coming soon" page (with a countdown once LAUNCH_AT is set)
            # until the site moves there: then OCTAGON_PUBLIC_ORIGIN changes and COMING_SOON_HOSTS is removed.
            if unquote(urlsplit(self.path).path) == "/robots.txt":
                body, content_type = "User-agent: *\nAllow: /\n", "text/plain; charset=utf-8"
            else:
                body = (ROOT / "coming-soon.html").read_text()
                body = body.replace("{{LAUNCH}}", launch_time())
                content_type = "text/html; charset=utf-8"
            payload = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-cache")
            self.send_header("X-Robots-Tag", "noindex")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def send_asset(self, target, payload, etag, vary, encoding=None):
            # The ETag lets returning visitors revalidate without downloading the file again.
            if etag in {tag.strip() for tag in self.headers.get("If-None-Match", "").split(",")}:
                self.send_response(304)
                self.send_header("ETag", etag)
                self.send_header("Vary", vary)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", self.guess_type(str(target)))
            if encoding:
                self.send_header("Content-Encoding", encoding)
            self.send_header("Vary", vary)
            self.send_header("ETag", etag)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def index_page(self, home, url, entry=None, lang="es"):
            """index.html with absolute asset paths and, for shared addresses, that page's own metadata."""
            body = (ROOT / "index.html").read_text()
            if lang != "es":
                body = body.replace('<html lang="es">', f'<html lang="{lang}">', 1)
            # Shared addresses live below /, so relative asset paths must resolve from the root.
            body = body.replace('<meta charset="utf-8" />', '<meta charset="utf-8" />\n    <base href="/" />', 1)
            # The canonical address has no language; og:url keeps it, so each language gets its own cached preview.
            shared = url + (f"?lang={lang}" if lang != "es" else "")
            locale = {"es": "es_ES", "en": "en_US", "ca": "ca_ES"}[lang]
            metadata = (f'<link rel="canonical" href="{escape(url, quote=True)}" />\n<meta property="og:url" content="{escape(shared, quote=True)}" />'
                        f'\n<meta property="og:locale" content="{locale}" />')
            poster = home_poster()
            if poster and not entry:
                metadata += f'\n<link rel="preload" as="image" href="/{escape(poster, quote=True)}" fetchpriority="high" />'
            # Shared links always carry an image: the page's own photo, or the CageInfo card.
            if not (entry and entry.get("image")):
                metadata += (f'\n<meta property="og:image" content="{escape(home, quote=True)}assets/images/brand/ufcinfo-share.jpg" />'
                             '\n<meta property="og:image:width" content="1200" />\n<meta property="og:image:height" content="630" />'
                             '\n<meta property="og:image:alt" content="CageInfo: carteleras, luchadores, rankings y Pick’em de UFC" />'
                             '\n<meta name="twitter:card" content="summary_large_image" />')
            if entry:
                title, description = escape(entry["title"]), escape(entry["description"], quote=True)
                body = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", body, count=1, flags=re.S)
                body = re.sub(r'(<meta\s+name="description"\s+content=")[^"]*', lambda m: m[1] + description, body, count=1)
                body = re.sub(r'(<meta property="og:title" content=")[^"]*', lambda m: m[1] + escape(entry["title"], quote=True), body, count=1)
                body = re.sub(r'(<meta property="og:description" content=")[^"]*', lambda m: m[1] + description, body, count=1)
                body = body.replace('<meta property="og:type" content="website" />', '<meta property="og:type" content="profile" />' if "/luchadores/" in url else '<meta property="og:type" content="website" />', 1)
                image = entry.get("image")
                if image:
                    image = image if image.startswith("https://") else home + image.lstrip("/")
                    metadata += f'\n<meta property="og:image" content="{escape(image, quote=True)}" />\n<meta name="twitter:card" content="summary_large_image" />'
                if isinstance(entry.get("ld"), dict):
                    # Structured data (schema.org Person or SportsEvent) so search engines know what the page is about.
                    data = {"@context": "https://schema.org", **entry["ld"], "url": url, "description": entry["description"],
                            "inLanguage": lang}
                    if image:
                        data["image"] = image
                    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
                    metadata += f'\n<script type="application/ld+json">{payload}</script>'
            return body.replace("</head>", metadata + "\n</head>", 1)

        def send_error(self, code, message=None, explain=None):
            # Visitors who follow a broken link get a branded page instead of Python's default one.
            if code == 404 and self.command == "GET" and not urlsplit(self.path).path.startswith("/api/"):
                try:
                    payload = (ROOT / "assets/404.html").read_bytes()
                except OSError:
                    return super().send_error(code, message, explain)
                self.send_response(404)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            return super().send_error(code, message, explain)

        def do_HEAD(self):
            # Avoid SimpleHTTPRequestHandler bypassing the static-file allowlist.
            self.send_error(405)

        def do_POST(self):
            self.handle_api()

        def do_PUT(self):
            self.handle_api()

    Handler.recent_summaries = recent_summaries
    Handler.robot_watch = robot_watch
    Handler.card_followup = card_followup
    Handler.admin = admin
    return Handler


def fighter_ids():
    initial = json.loads((ROOT / "docs/fighter-details-sources.json").read_text())
    additional = json.loads((ROOT / "docs/fighter-directory-sources.json").read_text())
    return set(initial) | {f["id"] for f in additional}


def start_alive_marks(admin, every=60):
    """A mark every minute; on start, a long gap since the last one is saved as a server stop (owner's panel)."""
    def run():
        starting = True
        while True:
            try:
                admin.mark_alive(starting)
                starting = False
            except sqlite3.Error as error:
                print(f"alive_mark error {type(error).__name__}", flush=True)
            time.sleep(every)
    threading.Thread(target=run, name="alive-marks", daemon=True).start()


def start_local_backups(database, folder, every=3600):
    """One copy a day on the server's own disk; checked every hour so a restart never skips a day."""
    def run():
        while True:
            try:
                made = database.snapshot(folder, time.strftime("%Y-%m-%d", time.gmtime()))
                if made:
                    print(f"local_backup ok {made.name}", flush=True)
            except (OSError, sqlite3.Error) as error:
                print(f"local_backup error {type(error).__name__}: {error}", flush=True)
            time.sleep(every)
    threading.Thread(target=run, name="local-backups", daemon=True).start()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8780)
    parser.add_argument("--database", default=str(ROOT / ".ufcinfo-data/accounts.sqlite3"))
    parser.add_argument("--public-origin", default=os.environ.get("OCTAGON_PUBLIC_ORIGIN") or os.environ.get("RENDER_EXTERNAL_URL"))
    args = parser.parse_args()
    origin = args.public_origin or f"http://127.0.0.1:{args.port}"
    parsed = urlsplit(origin)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.path or parsed.query or parsed.fragment:
        parser.error("--public-origin must be an origin such as https://octagon.example.com")
    if parsed.hostname not in {"127.0.0.1", "localhost", "::1"} and parsed.scheme != "https":
        parser.error("Public accounts require an HTTPS origin.")
    if args.host not in {"127.0.0.1", "localhost", "::1"} and not args.public_origin:
        parser.error("A public listener requires --public-origin; use HTTPS through a reverse proxy.")
    database = Database(args.database)
    handler = make_handler(database, origin, fighter_ids())
    if not os.environ.get("UFCINFO_NO_SUMMARIES"):
        handler.recent_summaries.start()   # Eurosport summaries in the days after a card (recent_summaries.py).
    if not os.environ.get("UFCINFO_NO_ROBOT_WATCH"):
        handler.robot_watch.start()   # Email when a card is near and no robot is connected (robot_watch.py).
    if not os.environ.get("UFCINFO_NO_CARD_FOLLOWUP"):
        handler.card_followup.start()   # Email if results, Pick'em, records or summaries are missing after a card.
    start_alive_marks(handler.admin)
    if not os.environ.get("UFCINFO_NO_LOCAL_BACKUP"):
        start_local_backups(database, Path(args.database).parent / "backups")
    server = ThreadingHTTPServer((args.host, args.port), handler)
    print(f"Octagon: {origin} — database: {args.database}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()

