"""Owner's control panel (/admin): site status, robots, users and Pick'em, and visitor errors.

Only the account named in Render's SITE_OWNER setting can read it; the server answers 404 to anyone else.
"""
import hashlib
import json
import re
import secrets
import shutil
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ERROR_DAYS = 30      # Visitor errors not seen again in this time are forgotten.
ERROR_ROWS = 200     # At most this many different errors are kept.
JOB_HOURS = 30       # A data job without a good run in this time needs a look.
BACKUP_HOURS = 50    # Same threshold as scripts/check-data-health.py.
DOWN_AFTER = 180     # Seconds without the server's minute mark that count as a stop (a deploy takes ~1–2 min).
VISIT_DAYS = 400     # Daily visit totals kept.
VIEWS = {"inicio", "eventos", "luchadores", "rankings", "laboratorio", "pickem", "guardados", "rumores"}
BOTS = re.compile(r"bot|crawl|spider|slurp|headless|lighthouse|preview|facebookexternalhit|curl|python|wget", re.I)
JOB_NAMES = {"events": "Eventos y carteleras", "results": "Resultados", "rankings": "Rankings",
             "photos": "Fotos de luchadores", "records": "Récords", "stats": "Estadísticas",
             "videos": "Vídeos", "rumors": "Rumores"}


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS client_errors (
        key TEXT PRIMARY KEY, message TEXT NOT NULL, source TEXT, view TEXT, browser TEXT, line INTEGER,
        col INTEGER, first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL, count INTEGER NOT NULL)""")
    db.execute("CREATE TABLE IF NOT EXISTS admin_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    # Server stops: from the last minute mark before the stop to the start after it.
    db.execute("CREATE TABLE IF NOT EXISTS downtime (started INTEGER NOT NULL, ended INTEGER NOT NULL)")
    # Visits without cookies: daily totals only. A visitor is told apart within one day by a hash of a random
    # salt of that day, the address and the browser; the salt and the hashes are deleted the next day.
    db.execute("""CREATE TABLE IF NOT EXISTS visit_days (day TEXT PRIMARY KEY, visitors INTEGER NOT NULL DEFAULT 0,
        views INTEGER NOT NULL DEFAULT 0, mobile INTEGER NOT NULL DEFAULT 0, desktop INTEGER NOT NULL DEFAULT 0,
        app INTEGER NOT NULL DEFAULT 0)""")
    db.execute("CREATE TABLE IF NOT EXISTS visit_seen (day TEXT NOT NULL, hash TEXT NOT NULL, PRIMARY KEY (day, hash))")
    db.execute("""CREATE TABLE IF NOT EXISTS visit_counts (day TEXT NOT NULL, kind TEXT NOT NULL, name TEXT NOT NULL,
        count INTEGER NOT NULL, PRIMARY KEY (day, kind, name))""")


def robot_availability(slots, now):
    """Share of 5-minute slots with a report in the last 24 hours and 7 days (counted from the robot's first report
    when it is newer), and the last 24 hours in 48 half hours (share of their six slots with a report; None before
    the robot's first report)."""
    current = now // 300
    if not slots:
        return None
    first = min(slots)
    def share(span):
        start = max(current - span + 1, first)
        return round(100 * sum(1 for s in slots if s >= start) / (current - start + 1))
    strip = []
    for half in range(47, -1, -1):
        block = range(current - half * 6 - 5, current - half * 6 + 1)
        strip.append(None if block[-1] < first else round(sum(1 for s in block if s in slots) / len([s for s in block if s >= first]), 2))
    return {"day": share(288), "week": share(7 * 288), "strip": strip}


def restart_pending(row):
    """«Reiniciar» asked for in Tus robots and the robot has not started again since."""
    return bool(row and row["restart_requested"] and (row["started_at"] is None or row["started_at"] < row["restart_requested"]))


class AdminPanel:
    def __init__(self, root, database, competition, robot_watch, admins, owner, robot_version, clock=time.time):
        self.root, self.database, self.competition = Path(root), database, competition
        self.robot_watch, self.admins, self.owner = robot_watch, admins, owner
        self.robot_version, self.clock = robot_version, clock
        self.started = int(clock())
        with database.connect() as db:
            setup(db)

    def is_owner(self, row):
        owner = self.owner()
        return bool(row and owner and row["username"].lower() == owner)

    # Visitor errors -------------------------------------------------------------------------------------------
    def record_error(self, fields):
        """Group the same error (message, file, line, section) and count how often it happens."""
        now = int(self.clock())
        key = hashlib.sha256("|".join(str(fields.get(k) or "") for k in ("message", "source", "line", "view")).encode()).hexdigest()[:24]
        with self.database.connect() as db:
            setup(db)
            db.execute("""INSERT INTO client_errors (key,message,source,view,browser,line,col,first_seen,last_seen,count)
                          VALUES (?,?,?,?,?,?,?,?,?,1)
                          ON CONFLICT(key) DO UPDATE SET last_seen=excluded.last_seen, count=count+1, browser=excluded.browser""",
                       (key, fields.get("message") or "(sin mensaje)", fields.get("source"), fields.get("view"),
                        fields.get("browser"), fields.get("line"), fields.get("column"), now, now))
            db.execute("DELETE FROM client_errors WHERE last_seen<?", (now - ERROR_DAYS * 86400,))
            db.execute("""DELETE FROM client_errors WHERE key NOT IN
                          (SELECT key FROM client_errors ORDER BY last_seen DESC LIMIT ?)""", (ERROR_ROWS,))

    def clear_errors(self, key=None):
        with self.database.connect() as db:
            setup(db)
            if key:
                db.execute("DELETE FROM client_errors WHERE key=?", (key,))
            else:
                db.execute("DELETE FROM client_errors")

    def note(self, key, value=None):
        with self.database.connect() as db:
            setup(db)
            db.execute("INSERT OR REPLACE INTO admin_meta (key,value) VALUES (?,?)", (key, str(int(self.clock()) if value is None else value)))

    # Server stops ---------------------------------------------------------------------------------------------
    def mark_alive(self, starting=False):
        """Called every minute. On start, a long gap since the last mark is saved as a stop."""
        now = int(self.clock())
        with self.database.connect() as db:
            setup(db)
            last = db.execute("SELECT value FROM admin_meta WHERE key='alive'").fetchone()
            if starting and last and last["value"].isdigit() and now - int(last["value"]) > DOWN_AFTER:
                db.execute("INSERT INTO downtime (started, ended) VALUES (?,?)", (int(last["value"]), now))
            db.execute("INSERT OR REPLACE INTO admin_meta (key,value) VALUES ('alive',?)", (str(now),))
            db.execute("DELETE FROM downtime WHERE ended<?", (now - 90 * 86400,))

    # Visits -------------------------------------------------------------------------------------------------
    def record_visit(self, data, address, agent):
        """One page view. `entry` marks the first view of a page load; anything else is a change of section."""
        if not agent or BOTS.search(agent):
            return False
        view = data.get("view") if data.get("view") in VIEWS else "inicio"
        device = "mobile" if data.get("device") == "mobile" else "desktop"
        now = self.clock()
        day = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d")
        source = None
        if data.get("entry") and isinstance(data.get("ref"), str):
            host = data["ref"].strip().lower().removeprefix("www.")[:60]
            if re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", host):
                source = host
        with self.database.connect() as db:
            setup(db)
            salt = db.execute("SELECT value FROM admin_meta WHERE key=?", ("visit_salt_" + day,)).fetchone()
            if not salt:
                db.execute("DELETE FROM admin_meta WHERE key LIKE 'visit_salt_%'")
                db.execute("DELETE FROM visit_seen WHERE day<>?", (day,))
                salt = secrets.token_hex(16)
                db.execute("INSERT OR IGNORE INTO admin_meta (key,value) VALUES (?,?)", ("visit_salt_" + day, salt))
                salt = db.execute("SELECT value FROM admin_meta WHERE key=?", ("visit_salt_" + day,)).fetchone()["value"]
            else:
                salt = salt["value"]
            visitor = hashlib.sha256(f"{salt}|{address}|{agent}".encode()).hexdigest()[:20]
            new = db.execute("INSERT OR IGNORE INTO visit_seen (day, hash) VALUES (?,?)", (day, visitor)).rowcount == 1
            db.execute("INSERT OR IGNORE INTO visit_days (day) VALUES (?)", (day,))
            db.execute(f"""UPDATE visit_days SET views=views+1{", visitors=visitors+1, " + device + "=" + device + "+1" if new else ""}
                           {", app=app+1" if new and data.get("app") else ""} WHERE day=?""", (day,))
            counts = [("view", view)] + ([("source", source)] if source else [])
            for kind, name in counts:
                db.execute("""INSERT INTO visit_counts (day, kind, name, count) VALUES (?,?,?,1)
                              ON CONFLICT(day, kind, name) DO UPDATE SET count=count+1""", (day, kind, name))
            oldest = datetime.fromtimestamp(now - VISIT_DAYS * 86400, timezone.utc).strftime("%Y-%m-%d")
            db.execute("DELETE FROM visit_days WHERE day<?", (oldest,))
            db.execute("DELETE FROM visit_counts WHERE day<?", (oldest,))
        return True

    def visits(self, now):
        today = datetime.fromtimestamp(now, timezone.utc).date()
        days = [(today - timedelta(days=n)).isoformat() for n in range(29, -1, -1)]
        with self.database.connect() as db:
            setup(db)
            rows = {r["day"]: dict(r) for r in db.execute("SELECT * FROM visit_days WHERE day>=?", (days[0],))}
            counts = [dict(r) for r in db.execute(
                "SELECT kind, name, SUM(count) AS n FROM visit_counts WHERE day>=? GROUP BY kind, name ORDER BY n DESC", (days[0],))]
        daily = [{"day": d, "visitors": rows.get(d, {}).get("visitors", 0), "views": rows.get(d, {}).get("views", 0)} for d in days]
        total = lambda key, n: sum(rows.get(d, {}).get(key, 0) for d in days[-n:])
        return {"daily": daily, "today": daily[-1], "week": {"visitors": total("visitors", 7), "views": total("views", 7)},
                "month": {"visitors": total("visitors", 30), "views": total("views", 30)},
                "devices": {"mobile": total("mobile", 30), "desktop": total("desktop", 30), "app": total("app", 30)},
                "sections": [{"name": c["name"], "views": c["n"]} for c in counts if c["kind"] == "view"],
                "sources": [{"name": c["name"], "visits": c["n"]} for c in counts if c["kind"] == "source"][:10]}

    # Overview -------------------------------------------------------------------------------------------------
    def overview(self, owner_row, commit=None):
        now = int(self.clock())
        status = self.site_status(now, commit)
        robots = self.robots(owner_row, now)
        users, pickem = self.people(now)
        with self.database.connect() as db:
            setup(db)
            errors = [dict(r) for r in db.execute("SELECT * FROM client_errors ORDER BY last_seen DESC LIMIT 100")]
            stops = [dict(r) for r in db.execute("SELECT * FROM downtime WHERE ended>? ORDER BY started DESC LIMIT 20",
                                                 (now - 30 * 86400,))]
            followups = []
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='card_followups'").fetchone():
                followups = [dict(r) for r in db.execute(
                    "SELECT event_id, check_no, checked_at, ok FROM card_followups ORDER BY checked_at DESC LIMIT 6")]
        alerts = list(status.pop("alerts"))
        if robots["nextCard"] and robots["nextCard"].get("warning"):
            alerts.append("Se acerca una velada y no hay ningún robot conectado.")
        if any(not f["ok"] for f in followups[:2]):
            alerts.append("La revisión tras la última velada encontró datos que faltaban (te llegó por correo).")
        recent_errors = sum(e["count"] for e in errors if e["last_seen"] > now - 86400)
        if recent_errors:
            alerts.append(f"{recent_errors} error{'es' if recent_errors != 1 else ''} de visitantes en las últimas 24 horas.")
        long_stops = [x for x in stops if x["ended"] > now - 86400 and x["ended"] - x["started"] > 10 * 60]
        if long_stops:
            alerts.append(f"El servidor estuvo parado {round((long_stops[0]['ended'] - long_stops[0]['started']) / 60)} min en las últimas 24 horas.")
        status["stops"] = stops
        return {"now": now, "alerts": alerts, "status": status, "robots": robots, "users": users, "visits": self.visits(now),
                "pickem": pickem, "followups": followups, "errors": [{
                    "key": e["key"], "message": e["message"], "source": e["source"], "view": e["view"], "browser": e["browser"],
                    "line": e["line"], "column": e["col"], "firstSeen": e["first_seen"], "lastSeen": e["last_seen"], "count": e["count"],
                } for e in errors]}

    def site_status(self, now, commit):
        alerts, jobs = [], []
        try:
            health = json.loads((self.root / "assets/data/sync-health.json").read_text())["jobs"]
        except (OSError, ValueError, KeyError, TypeError):
            health = {}
            alerts.append("No se puede leer el estado de las actualizaciones de datos.")
        for kind, job in sorted(health.items()):
            if not isinstance(job, dict):
                continue
            last = _stamp(job.get("lastSuccessAt"))
            failures = job.get("consecutiveFailures") or 0
            late = kind != "rumors" and (last is None or now - last > JOB_HOURS * 3600)
            if failures >= 2 or late:
                alerts.append(f"{JOB_NAMES.get(kind, kind)}: " + (f"{failures} intentos fallidos seguidos." if failures >= 2
                                                                   else "sin actualizar en más de 30 horas."))
            jobs.append({"id": kind, "name": JOB_NAMES.get(kind, kind), "status": job.get("status"), "lastSuccess": last,
                         "attempted": _stamp(job.get("attemptedAt")), "failures": failures, "pending": job.get("pending") or 0,
                         "late": late})
        folder = Path(self.database.path).parent / "backups"
        local = sorted(folder.glob("accounts-*.sqlite3"), reverse=True) if folder.is_dir() else []
        with self.database.connect() as db:
            setup(db)
            meta = {r["key"]: r["value"] for r in db.execute("SELECT * FROM admin_meta")}
        github = int(meta["backup_download"]) if meta.get("backup_download", "").isdigit() else None
        if github is None or now - github > BACKUP_HOURS * 3600:
            alerts.append("La copia de seguridad de GitHub no ha pasado en más de 50 horas.")
        healthy, checks = self.database.health()
        if not healthy:
            alerts.append("El servidor ve un problema en la base de datos o en el disco.")
        try:
            disk = shutil.disk_usage(Path(self.database.path).parent)
            disk_info = {"freeMB": disk.free // 2**20, "totalMB": disk.total // 2**20}
        except OSError:
            disk_info = {"freeMB": None, "totalMB": None}
        return {"alerts": alerts, "jobs": jobs, "server": {"startedAt": self.started, "commit": (commit or "")[:7] or None,
                                                          "healthy": healthy, **disk_info,
                                                          "databaseKB": _size(self.database.path) // 1024},
                "backups": {"github": github, "local": [{"day": f.name[9:19], "sizeKB": _size(f) // 1024} for f in local]}}

    def robots(self, owner_row, now):
        admins = self.admins()
        with self.database.connect() as db:
            accounts = [dict(r) for r in db.execute("SELECT id, username FROM users")]
            accounts = [a for a in accounts if a["username"].lower() in admins]
            tables = {r["name"] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            people = []
            for account in sorted(accounts, key=lambda a: a["username"].lower()):
                current, robots, rejected = set(), [], []
                if "robot_tokens" in tables:
                    current = {r["token_hash"] for r in db.execute("SELECT token_hash FROM robot_tokens WHERE user_id=?", (account["id"],))}
                if "robot_status" in tables:
                    rows = db.execute("SELECT * FROM robot_status WHERE user_id=? AND last_seen>? ORDER BY last_seen DESC",
                                      (account["id"], now - 30 * 86400)).fetchall()
                    beats = {}
                    if "robot_beats" in tables and account["id"] == owner_row["id"]:
                        for b in db.execute("SELECT name, slot FROM robot_beats WHERE user_id=? AND slot>=?", (account["id"], now // 300 - 7 * 288)):
                            beats.setdefault(b["name"], set()).add(b["slot"])
                    for r in rows:
                        robot = {"name": r["name"], "kind": r["kind"], "version": r["version"], "state": r["state"],
                                 "lastSeen": r["last_seen"], "keyCurrent": r["token_hash"] in current,
                                 "online": now - r["last_seen"] < 15 * 60}
                        columns = r.keys()
                        if account["id"] == owner_row["id"] and "system" in columns:
                            # Your own robots in full, as in «Tus robots» (other accounts' robots stay summarised).
                            robot.update({"detail": r["detail"], "lastSent": r["last_sent"], "address": r["address"],
                                "system": json.loads(r["system"]) if r["system"] else None, "log": json.loads(r["log"]) if r["log"] else [],
                                "check": None if r["check_at"] is None else {"ok": bool(r["check_ok"]), "at": r["check_at"], "detail": r["check_detail"]},
                                "checkSeconds": r["check_seconds"], "availability": robot_availability(beats.get(r["name"], set()), now),
                                "checkRequested": bool(r["check_requested"] and (r["check_at"] is None or r["check_at"] < r["check_requested"])),
                                "restartRequested": restart_pending(r)})
                        robots.append(robot)
                if "robot_rejected" in tables:
                    rejected = [{"name": r["name"], "lastSeen": r["last_seen"]} for r in db.execute(
                        "SELECT * FROM robot_rejected WHERE user_id=? AND last_seen>? ORDER BY last_seen DESC", (account["id"], now - 7 * 86400))]
                people.append({"username": account["username"], "robots": robots, "rejected": rejected, "you": account["id"] == owner_row["id"]})
        return {"latestVersion": self.robot_version, "people": people,
                "nextCard": self.robot_watch.card_state(owner_row["id"]) if self.robot_watch else None}

    def people(self, now):
        with self.database.connect() as db:
            columns = {r["name"] for r in db.execute("PRAGMA table_info(users)")}
            created = "created_at" if "created_at" in columns else "NULL"
            users = [dict(r) for r in db.execute(f"SELECT id, username, email_verified, google_sub, {created} AS created FROM users")]
            sessions = db.execute("SELECT COUNT(DISTINCT user_id) FROM sessions WHERE expires_at>?", (now,)).fetchone()[0]
            tables = {r["name"] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            entries = [dict(r) for r in db.execute("SELECT event_id, COUNT(*) AS n FROM pickem_entries GROUP BY event_id")] \
                if "pickem_entries" in tables else []
        recent = sorted((u for u in users if u["created"]), key=lambda u: u["created"], reverse=True)
        summary = {"total": len(users), "verifiedEmail": sum(1 for u in users if u["email_verified"]),
                   "google": sum(1 for u in users if u["google_sub"]), "signedIn": sessions,
                   "new7": sum(1 for u in recent if u["created"] > now - 7 * 86400),
                   "new30": sum(1 for u in recent if u["created"] > now - 30 * 86400),
                   "recent": [{"username": u["username"], "createdAt": u["created"]} for u in recent[:8]]}
        pickem = {"next": None, "events": [], "leaders": []}
        if self.competition:
            state = self.competition.state(None)
            by_event = {e["event_id"]: e["n"] for e in entries}
            for item in state["events"]:
                if item["event"]["id"] == state["nextEventId"]:
                    pickem["next"] = {"id": item["event"]["id"], "title": item["event"].get("title") or item["event"]["id"],
                                      "closesAt": int(item["closesAt"] / 1000), "closed": item["closed"],
                                      "entries": by_event.get(item["event"]["id"], 0),
                                      "bouts": len(item["event"].get("bouts") or [])}
            board = self.competition.leaderboard("all", 1, None)
            pickem["leaders"] = [{k: r.get(k) for k in ("position", "alias", "score", "correct", "total", "played")}
                                 for r in (board.get("rows") or board.get("entries") or [])[:10]]
            pickem["players"] = board.get("total") if isinstance(board.get("total"), int) else len(board.get("rows") or [])
            pickem["entriesTotal"] = sum(by_event.values())
        return summary, pickem


def _stamp(value):
    from datetime import datetime
    try:
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return int(stamp.timestamp()) if stamp.tzinfo else None
    except ValueError:
        return None


def _size(path):
    try:
        return Path(path).stat().st_size
    except OSError:
        return 0
