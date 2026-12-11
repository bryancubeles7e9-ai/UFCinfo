"""Owner's control panel (/admin): only SITE_OWNER reads it; visitor errors are grouped and kept."""
import http.client
import json
import time
import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from server import Database, fighter_ids, make_handler


class AdminPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.env = mock.patch.dict(os.environ, {"SITE_OWNER": "Jefe", "LIVE_ADMINS": "jefe,amigo"})
        cls.env.start()
        cls.database = Database(Path(cls.directory.name) / "accounts.sqlite3")
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(cls.database, "http://127.0.0.1:1", fighter_ids()))
        cls.port = cls.server.server_port
        cls.origin = f"http://127.0.0.1:{cls.port}"
        cls.server.RequestHandlerClass = make_handler(cls.database, cls.origin, fighter_ids())
        cls.server.RequestHandlerClass.log_message = lambda *args: None
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.env.stop()
        cls.directory.cleanup()

    def request(self, method, path, data=None, cookie=None, csrf=None, raw=False):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Origin": self.origin}
        if cookie:
            headers["Cookie"] = cookie
        if csrf:
            headers["X-Octagon-CSRF"] = csrf
        payload = json.dumps(data) if data is not None else None
        if payload:
            headers["Content-Type"] = "application/json"
        conn.request(method, path, payload, headers)
        response = conn.getresponse()
        body = response.read()
        cookie_set = response.getheader("Set-Cookie")
        result = (response.status, body if raw else json.loads(body or b"null"),
                  cookie_set.split(";")[0] if cookie_set else None, dict(response.getheaders()))
        conn.close()
        return result

    def account(self, username):
        status, data, cookie, _ = self.request("POST", "/api/auth/register", {"username": username, "password": "first-password-123"})
        self.assertEqual(status, 201, data)
        return data, cookie

    def owner(self):
        """The owner's session, whichever test signs up first."""
        status, data, cookie, _ = self.request("POST", "/api/auth/login", {"username": "jefe", "password": "first-password-123"})
        return (data, cookie) if status == 200 else self.account("jefe")

    def test_only_the_owner_reads_the_panel(self):
        owner, cookie = self.owner()
        friend, friend_cookie = self.account("amigo")
        self.assertTrue(owner["user"]["siteOwner"])
        self.assertFalse(friend["user"]["siteOwner"], "LIVE_ADMINS alone is not enough")
        self.assertTrue(friend["user"]["liveAdmin"], "the friend keeps the robots")
        for who in (None, friend_cookie):
            self.assertEqual(self.request("GET", "/api/admin/overview", cookie=who)[0], 404)
            self.assertEqual(self.request("POST", "/api/admin/errors/clear", {}, cookie=who, csrf=friend["csrf"])[0], 404)
        status, data, _, _ = self.request("GET", "/api/admin/overview", cookie=cookie)
        self.assertEqual(status, 200, data)
        self.assertEqual({p["username"] for p in data["robots"]["people"]}, {"jefe", "amigo"})
        self.assertGreaterEqual(data["users"]["total"], 2)
        self.assertGreaterEqual(data["users"]["new7"], 2, "sign-up time is kept for new accounts")
        self.assertIn("amigo", [u["username"] for u in data["users"]["recent"]])
        self.assertNotIn("@", json.dumps(data["users"]), "no emails in the panel")
        # Without the CSRF token, nothing is cleared.
        self.assertEqual(self.request("POST", "/api/admin/errors/clear", {}, cookie=cookie)[0], 403)

    def test_your_robot_in_full_others_summarised(self):
        owner, cookie = self.owner()
        friend = self.request("POST", "/api/auth/login", {"username": "amigo", "password": "first-password-123"})
        friend = (friend[1], friend[2]) if friend[0] == 200 else self.account("amigo")
        now = int(time.time())
        system = json.dumps({"os": "Ubuntu 24.04", "memFree": 3000, "memTotal": 3800, "service": "systemd"})
        with self.database.connect() as db:
            for user, name in ((owner["user"]["id"], "vps"), (friend[0]["user"]["id"], "casa-amigo")):
                db.execute("""INSERT OR REPLACE INTO robot_status (user_id, name, kind, token_hash, last_seen, version, state, system, log, address)
                              VALUES (?,?,?,?,?,?,?,?,?,?)""", (user, name, "pc", "x", now, 7, "esperando", system, '["hola"]', "146.59.1.2"))
                db.execute("INSERT OR IGNORE INTO robot_beats VALUES (?,?,?)", (user, name, now // 300))
        people = {p["username"]: p for p in self.request("GET", "/api/admin/overview", cookie=cookie)[1]["robots"]["people"]}
        mine = people["jefe"]["robots"][0]
        self.assertTrue(people["jefe"]["you"])
        self.assertEqual((mine["system"]["os"], mine["address"], mine["log"]), ("Ubuntu 24.04", "146.59.1.2", ["hola"]))
        self.assertEqual(mine["availability"]["day"], 100)
        theirs = people["amigo"]["robots"][0]
        self.assertFalse(people["amigo"]["you"])
        self.assertNotIn("address", theirs, "another account's server address is not shown")
        self.assertNotIn("system", theirs)

    def test_page_is_served_but_not_indexed(self):
        status, body, _, headers = self.request("GET", "/admin", raw=True)
        self.assertEqual(status, 200)
        self.assertIn(b"/assets/js/admin.js", body)
        self.assertIn("noindex", headers.get("X-Robots-Tag", ""))
        self.assertIn(b"Disallow: /admin", self.request("GET", "/robots.txt", raw=True)[1])

    def test_visitor_errors_are_grouped_counted_and_cleared(self):
        _, cookie = self.owner()
        error = {"message": "TypeError: x is null", "source": "/assets/js/app.bundle.js", "line": 10, "column": 4, "view": "eventos"}
        for _ in range(3):
            self.assertEqual(self.request("POST", "/api/client-errors", error)[0], 202)
        self.request("POST", "/api/client-errors", {**error, "line": 99})
        status, data, _, _ = self.request("GET", "/api/admin/overview", cookie=cookie)
        counts = sorted(e["count"] for e in data["errors"] if e["message"] == "TypeError: x is null")
        self.assertEqual(counts, [1, 3])
        self.assertTrue(any("errores de visitantes" in a for a in data["alerts"]))
        csrf = self.request("GET", "/api/auth/session", cookie=cookie)[1]["csrf"]
        key = next(e["key"] for e in data["errors"] if e["count"] == 3)
        self.assertEqual(self.request("POST", "/api/admin/errors/clear", {"key": key}, cookie=cookie, csrf=csrf)[0], 200)
        data = self.request("GET", "/api/admin/overview", cookie=cookie)[1]
        self.assertEqual([e["count"] for e in data["errors"]], [1])
        self.request("POST", "/api/admin/errors/clear", {}, cookie=cookie, csrf=csrf)
        self.assertEqual(self.request("GET", "/api/admin/overview", cookie=cookie)[1]["errors"], [])

    def visit(self, data, agent="Mozilla/5.0 (iPhone) Safari", address="81.40.1.7", cookie=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Origin": self.origin, "Content-Type": "application/json", "User-Agent": agent, "X-Forwarded-For": "1.2.3.4, " + address + ", 172.64.0.1", "CF-Connecting-IP": address}
        if cookie:
            headers["Cookie"] = cookie
        conn.request("POST", "/api/visit", json.dumps(data), headers)
        status = conn.getresponse().status
        conn.close()
        return status

    def test_visits_are_counted_without_cookies(self):
        _, cookie = self.owner()
        before = self.request("GET", "/api/admin/overview", cookie=cookie)[1]["visits"]
        self.assertEqual(self.visit({"view": "inicio", "entry": True, "device": "mobile", "ref": "www.google.com"}), 202)
        self.visit({"view": "rankings", "device": "mobile"})
        self.visit({"view": "rankings", "device": "mobile"}, address="81.40.1.4")          # Another person.
        self.visit({"view": "eventos", "device": "desktop"}, agent="Googlebot/2.1")           # Crawlers do not count.
        self.visit({"view": "<script>", "device": "desktop"}, address="81.40.1.9")       # Unknown section → inicio.
        self.visit({"view": "pickem", "device": "mobile"}, address="81.40.1.10", cookie=cookie)   # The owner does not count.
        after = self.request("GET", "/api/admin/overview", cookie=cookie)[1]["visits"]
        self.assertEqual(after["today"]["visitors"] - before["today"]["visitors"], 3)
        self.assertEqual(after["today"]["views"] - before["today"]["views"], 4)
        self.assertEqual(len(after["daily"]), 30)
        sections = {x["name"]: x["views"] for x in after["sections"]}
        self.assertEqual(sections.get("rankings"), 2)
        self.assertNotIn("pickem", sections)
        self.assertIn({"name": "google.com", "visits": 1}, after["sources"])
        self.assertEqual(after["devices"]["mobile"] - before["devices"]["mobile"], 2)
        with self.database.connect() as db:
            stored = json.dumps([list(r) for t in ("visit_days", "visit_counts", "visit_seen") for r in db.execute(f"SELECT * FROM {t}")])
        self.assertNotIn("81.40.1.7", stored, "addresses are never stored")
        self.assertNotIn("Set-Cookie", self.request("POST", "/api/visit", {"view": "inicio"})[3])

    def test_the_visitor_address_comes_from_cloudflare(self):
        from server import client_address
        self.assertEqual(client_address("10.24.1.5", "81.40.1.7"), "81.40.1.7", "behind Render")
        self.assertEqual(client_address("10.24.1.5", " 2a02:9130::1 "), "2a02:9130::1")
        self.assertEqual(client_address("10.24.1.5", "basura"), "10.24.1.5", "nothing usable: the socket's address")
        self.assertEqual(client_address("10.24.1.5", None), "10.24.1.5")
        self.assertEqual(client_address("81.40.1.7", "1.2.3.4"), "81.40.1.7", "no proxy in between: the header is ignored")

    def test_login_limit_is_per_visitor(self):
        """30 failed logins from one visitor do not lock out another one behind the same proxy."""
        def login(address, n):
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
            conn.request("POST", "/api/auth/login", json.dumps({"username": f"nadie{address[-2:]}x{n}", "password": "wrong-password-123"}),
                         {"Origin": self.origin, "Content-Type": "application/json", "CF-Connecting-IP": address,
                          "X-Forwarded-For": f"9.9.9.{n % 200}, {address}"})   # A made-up first entry changes nothing.
            status = conn.getresponse().status
            conn.close()
            return status
        statuses = [login("81.40.2.11", n) for n in range(31)]
        self.assertNotIn(429, statuses[:30])
        self.assertEqual(statuses[-1], 429, "the same visitor is limited after 30 tries")
        self.assertNotEqual(login("81.40.2.22", 0), 429, "another visitor is not")

    def test_server_stops_are_noted(self):
        _, cookie = self.owner()
        panel = self.server.RequestHandlerClass.admin
        clock = [1_000_000.0]
        real = panel.clock
        panel.clock = lambda: clock[0]
        try:
            panel.mark_alive(True)
            clock[0] += 120
            panel.mark_alive(True)          # A 2-minute restart (a deploy) is not a stop.
            clock[0] += 1500
            panel.mark_alive(True)          # 25 minutes without marks.
        finally:
            panel.clock = real
        with self.database.connect() as db:
            stops = [dict(r) for r in db.execute("SELECT * FROM downtime")]
        self.assertEqual([(x["started"], x["ended"]) for x in stops], [(1_000_120, 1_001_620)])

    def test_backup_download_is_noted(self):
        token = "t" * 40
        with mock.patch.dict(os.environ, {"OCTAGON_BACKUP_TOKEN": token, "SITE_OWNER": "dueno"}):
            _, cookie = self.account("dueno")
            with self.database.connect() as db:
                db.execute("DELETE FROM admin_meta")
            data = self.request("GET", "/api/admin/overview", cookie=cookie)[1]
            self.assertIn("La copia de seguridad de GitHub no ha pasado en más de 50 horas.", data["alerts"])
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
            conn.request("GET", "/api/admin/backup", headers={"Authorization": "Bearer " + token})
            self.assertEqual(conn.getresponse().status, 200)
            conn.close()
            data = self.request("GET", "/api/admin/overview", cookie=cookie)[1]
        self.assertIsNotNone(data["status"]["backups"]["github"])
        self.assertFalse(any("GitHub" in a for a in data["alerts"]))


if __name__ == "__main__":
    unittest.main()
