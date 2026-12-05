"""Live panel: only LIVE_ADMINS accounts mark results of a live card; everyone receives them, marked ones first."""
from datetime import datetime, timedelta, timezone
import http.client
import json
import os
import re
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import server
from server import Database, fighter_ids, make_handler
import live_results


class LivePanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        events = Path(cls.directory.name) / "events.json"
        start = datetime.now(timezone.utc) + timedelta(hours=1)
        events.write_text(json.dumps({"events": [{"id": "ufc-335", "type": "official", "status": "scheduled", "date": start.isoformat(),
            "bouts": [{"red": "Charles Oliveira", "blue": "Diego Lopes"}, {"red": "Roque Conceicao", "blue": "Nilson Rojas"}]}]}))
        cls.reads = []
        def official(slug):   # UFC.com shows nothing yet (as during a real card).
            cls.reads.append(slug)
            return "<html></html>"
        cls.live = mock.patch.object(server, "LiveResults", lambda _: live_results.LiveResults(events, read=official))
        cls.live.start()
        cls.env = mock.patch.dict(os.environ, {"LIVE_ADMINS": "Paco, otra, paco2"})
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
        cls.live.stop()
        cls.directory.cleanup()

    def request(self, method, path, data=None, cookie=None, csrf=None):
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
        body = json.loads(response.read() or b"null")
        cookie_set = response.getheader("Set-Cookie")
        conn.close()
        return response.status, body, cookie_set.split(";")[0] if cookie_set else None

    def account(self, username):
        status, data, cookie = self.request("POST", "/api/auth/register", {"username": username, "password": "first-password-123"})
        self.assertEqual(status, 201, data)
        return data, cookie

    def mark(self, data, cookie, csrf):
        return self.request("POST", "/api/admin/live-result", {"event": "ufc-335", **data}, cookie, csrf)

    def test_admin_marks_and_everyone_sees_it(self):
        admin, cookie = self.account("paco")
        self.assertTrue(admin["user"]["liveAdmin"])
        status, body, _ = self.mark({"red": "Roque Conceicao", "blue": "Nilson Rojas", "result": "blue", "method": "KO/TKO", "round": 2}, cookie, admin["csrf"])
        self.assertEqual(status, 200, body)
        status, public, _ = self.request("GET", "/api/live-results?event=ufc-335")
        self.assertEqual(status, 200)
        self.assertEqual(public["results"], [{"red": "Roque Conceicao", "blue": "Nilson Rojas", "winner": "Nilson Rojas", "outcome": None,
                                              "method": "KO/TKO", "round": "2", "time": None, "source": "manual"}])
        # Names in the other order, a draw, then cleared.
        self.assertEqual(self.mark({"red": "Diego Lopes", "blue": "Charles Oliveira", "result": "draw"}, cookie, admin["csrf"])[0], 200)
        self.assertEqual(self.mark({"red": "Charles Oliveira", "blue": "Diego Lopes", "result": "clear"}, cookie, admin["csrf"])[0], 200)
        results = self.request("GET", "/api/live-results?event=ufc-335")[1]["results"]
        self.assertEqual([r["blue"] for r in results], ["Nilson Rojas"])

    def test_other_accounts_and_bad_requests_are_refused(self):
        user, cookie = self.account("visitante")
        self.assertFalse(user["user"]["liveAdmin"])
        self.assertEqual(self.mark({"red": "Roque Conceicao", "blue": "Nilson Rojas", "result": "red"}, cookie, user["csrf"])[0], 403)
        admin, admin_cookie = self.account("otra")
        self.assertEqual(self.mark({"red": "Roque Conceicao", "blue": "Nilson Rojas", "result": "red"}, admin_cookie, "wrong")[0], 403)
        self.assertEqual(self.mark({"red": "Roque Conceicao", "blue": "Nilson Rojas", "result": "red"}, None, None)[0], 401)
        for bad in ({"red": "Nadie", "blue": "Nilson Rojas", "result": "red"}, {"red": "Roque Conceicao", "blue": "Nilson Rojas", "result": "winner"},
                    {"red": "Roque Conceicao", "blue": "Nilson Rojas", "result": "red", "method": "Patada"},
                    {"red": "Roque Conceicao", "blue": "Nilson Rojas", "result": "red", "round": 9}):
            self.assertEqual(self.mark(bad, admin_cookie, admin["csrf"])[0], 400, bad)
        self.assertEqual(self.request("POST", "/api/admin/live-result", {"event": "ufc-300", "red": "A", "blue": "B", "result": "red"}, admin_cookie, admin["csrf"])[0], 404)

    def test_unknown_or_not_live_cards_are_not_served(self):
        self.assertEqual(self.request("GET", "/api/live-results?event=ufc-300")[0], 404)
        self.assertEqual(self.request("GET", "/api/live-results?event=../etc")[0], 400)


    def raw_get(self, path):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("GET", path)
        response = conn.getresponse()
        body = response.read().decode()
        conn.close()
        return response.status, body

    def robot_send(self, key, results, event="ufc-335"):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        # The robot runs on UFC.com: another origin, authenticated by its own key.
        conn.request("POST", "/api/robot/live-results", json.dumps({"event": event, "results": results}),
                     {"Content-Type": "application/json", "Origin": "https://www.ufc.com", "Sec-Fetch-Site": "cross-site", "X-UFCinfo-Robot": key})
        response = conn.getresponse()
        body = json.loads(response.read() or b"null")
        conn.close()
        return response.status, body

    def test_robot_install_once_and_send_without_overriding_hand_marks(self):
        admin, cookie = self.account("Paco2")
        status, data, _ = self.request("POST", "/api/robot/install", {}, cookie, admin["csrf"])
        self.assertEqual(status, 200, data)
        path = "/" + data["url"].split("/", 3)[3]
        self.assertTrue(path.endswith("/ufcinfo-robot.user.js"))
        status, script = self.raw_get(path)
        self.assertEqual(status, 200)
        key = re.search(r'const KEY = "([^"]+)"', script)[1]
        self.assertIn("// ==UserScript==", script)
        self.assertEqual(self.raw_get(path)[0], 404, "The install link works once")
        # Start clean (other tests mark these bouts), then a hand mark; the robot cannot replace it, but adds the other bout.
        for red, blue in (("Charles Oliveira", "Diego Lopes"), ("Roque Conceicao", "Nilson Rojas")):
            self.mark({"red": red, "blue": blue, "result": "clear"}, cookie, admin["csrf"])
        self.mark({"red": "Charles Oliveira", "blue": "Diego Lopes", "result": "red", "method": "Sumisión"}, cookie, admin["csrf"])
        status, body = self.robot_send(key, [
            {"red": "Diego Lopes", "blue": "Charles Oliveira", "winner": "Diego Lopes", "method": "KO/TKO", "round": "1", "time": "0:45"},
            {"red": "Roque Conceicao", "blue": "Nilson Rojas", "winner": "Roque Conceicao", "method": "Decisión", "round": "3", "time": "5:00"},
            {"red": "Nadie", "blue": "Nilson Rojas", "winner": "Nadie"},
            {"red": "Roque Conceicao", "blue": "Nilson Rojas", "winner": "Otro"}])
        self.assertEqual(status, 200, body)
        self.assertEqual(body["saved"], 1)
        winners = {r["blue"]: r["winner"] for r in self.request("GET", "/api/live-results?event=ufc-335")[1]["results"]}
        self.assertEqual(winners["Diego Lopes"], "Charles Oliveira", "Hand mark kept")
        self.assertEqual(winners["Nilson Rojas"], "Roque Conceicao")
        self.assertEqual(self.robot_send("wrong-key", [])[0], 401)
        # A new install replaces the key.
        url = self.request("POST", "/api/robot/install", {}, cookie, admin["csrf"])[1]["url"]
        self.raw_get("/" + url.split("/", 3)[3])
        self.assertEqual(self.robot_send(key, [])[0], 401, "Old key revoked")

    def test_only_live_admins_install_the_robot(self):
        user, cookie = self.account("curioso")
        self.assertEqual(self.request("POST", "/api/robot/install", {}, cookie, user["csrf"])[0], 403)
        self.assertEqual(self.raw_get("/api/robot/install/" + "x" * 30 + "/ufcinfo-robot.user.js")[0], 404)


if __name__ == "__main__":
    unittest.main()
