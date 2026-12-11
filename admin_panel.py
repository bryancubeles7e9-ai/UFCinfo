"""Owner's control panel (/admin): site status, robots, users and Pick'em, and visitor errors.

Only the account named in Render's SITE_OWNER setting can read it; the server answers 404 to anyone else.
"""
import hashlib
import json
import shutil
import time
from pathlib import Path

ERROR_DAYS = 30      # Visitor errors not seen again in this time are forgotten.
ERROR_ROWS = 200     # At most this many different errors are kept.
JOB_HOURS = 30       # A data job without a good run in this time needs a look.
BACKUP_HOURS = 50    # Same threshold as scripts/check-data-health.py.
JOB_NAMES = {"events": "Eventos y carteleras", "results": "Resultados", "rankings": "Rankings",
             "photos": "Fotos de luchadores", "records": "Récords", "stats": "Estadísticas",
             "videos": "Vídeos", "rumors": "Rumores"}


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS client_errors (
        key TEXT PRIMARY KEY, message TEXT NOT NULL, source TEXT, view TEXT, browser TEXT, line INTEGER,
        col INTEGER, first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL, count INTEGER NOT NULL)""")
    db.execute("CREATE TABLE IF NOT EXISTS admin_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")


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

    # Overview -------------------------------------------------------------------------------------------------
    def overview(self, owner_row, commit=None):
        now = int(self.clock())
        status = self.site_status(now, commit)
        robots = self.robots(owner_row, now)
        users, pickem = self.people(now)
        with self.database.connect() as db:
            setup(db)
            errors = [dict(r) for r in db.execute("SELECT * FROM client_errors ORDER BY last_seen DESC LIMIT 100")]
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
        return {"now": now, "alerts": alerts, "status": status, "robots": robots, "users": users,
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
                    robots = [{"name": r["name"], "kind": r["kind"], "version": r["version"], "state": r["state"],
                               "lastSeen": r["last_seen"], "keyCurrent": r["token_hash"] in current,
                               "online": now - r["last_seen"] < 15 * 60}
                              for r in db.execute("SELECT * FROM robot_status WHERE user_id=? AND last_seen>? ORDER BY last_seen DESC",
                                                  (account["id"], now - 30 * 86400))]
                if "robot_rejected" in tables:
                    rejected = [{"name": r["name"], "lastSeen": r["last_seen"]} for r in db.execute(
                        "SELECT * FROM robot_rejected WHERE user_id=? AND last_seen>? ORDER BY last_seen DESC", (account["id"], now - 7 * 86400))]
                people.append({"username": account["username"], "robots": robots, "rejected": rejected})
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
