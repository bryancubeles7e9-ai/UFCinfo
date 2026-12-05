"""Live results robot: only LIVE_ADMINS accounts install it; its key sends results of a live card; everyone receives them."""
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

    def test_robot_install_once_send_and_correct(self):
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
        status, body = self.robot_send(key, [
            {"red": "Diego Lopes", "blue": "Charles Oliveira", "winner": "Diego Lopes", "method": "KO/TKO", "round": "1", "time": "0:45"},
            {"red": "Roque Conceicao", "blue": "Nilson Rojas", "winner": "Roque Conceicao", "method": "Decisión", "round": "3", "time": "5:00"},
            {"red": "Nadie", "blue": "Nilson Rojas", "winner": "Nadie"},
            {"red": "Roque Conceicao", "blue": "Nilson Rojas", "winner": "Otro"},
            {"red": "Roque Conceicao", "blue": "Nilson Rojas", "winner": "Roque Conceicao", "round": "9"}])
        self.assertEqual(status, 200, body)
        self.assertEqual(body["saved"], 2, "Only valid bouts of the card are saved")
        results = self.request("GET", "/api/live-results?event=ufc-335")[1]["results"]
        self.assertEqual({r["blue"]: r["winner"] for r in results}, {"Diego Lopes": "Diego Lopes", "Nilson Rojas": "Roque Conceicao"}, "Stored in the card's corners")
        # A correction from UFC.com replaces the earlier result.
        self.robot_send(key, [{"red": "Charles Oliveira", "blue": "Diego Lopes", "outcome": "nc", "winner": None}])
        results = self.request("GET", "/api/live-results?event=ufc-335")[1]["results"]
        self.assertEqual(next(r for r in results if r["red"] == "Charles Oliveira")["outcome"], "Sin resultado (No contest)")
        self.assertEqual(self.robot_send(key, [], event="ufc-300")[0], 404, "Only cards in their event window")
        self.assertEqual(self.robot_send("wrong-key", [])[0], 401)
        # A new install replaces the key.
        url = self.request("POST", "/api/robot/install", {}, cookie, admin["csrf"])[1]["url"]
        self.raw_get("/" + url.split("/", 3)[3])
        self.assertEqual(self.robot_send(key, [])[0], 401, "Old key revoked")

    def test_only_live_admins_install_the_robot(self):
        user, cookie = self.account("curioso")
        self.assertEqual(self.request("POST", "/api/robot/install", {}, cookie, user["csrf"])[0], 403)
        self.assertEqual(self.raw_get("/api/robot/install/" + "x" * 30 + "/ufcinfo-robot.user.js")[0], 404)


    def test_pc_robot_download_has_its_own_key(self):
        admin, cookie = self.account("otra")
        browser_url = self.request("POST", "/api/robot/install", {}, cookie, admin["csrf"])[1]["url"]
        browser_key = re.search(r'const KEY = "([^"]+)"', self.raw_get("/" + browser_url.split("/", 3)[3])[1])[1]
        status, data, _ = self.request("POST", "/api/robot/install", {"kind": "pc"}, cookie, admin["csrf"])
        self.assertTrue(data["url"].endswith("/ufcinfo_robot.py"), data)
        status, program = self.raw_get("/" + data["url"].split("/", 3)[3])
        self.assertEqual(status, 200)
        self.assertIn('"""Robot de resultados en directo de UFCinfo para tu PC', program)
        pc_key = re.search(r'^KEY = "([^"]+)"', program, re.M)[1]
        compile(program, "ufcinfo_robot.py", "exec")
        self.assertNotEqual(pc_key, browser_key)
        self.assertEqual(self.robot_send(pc_key, [])[0], 200, "PC key works")
        self.assertEqual(self.robot_send(browser_key, [])[0], 200, "Installing the PC robot keeps the browser key")
        # A .user.js link cannot download the PC program (and the other way round).
        url = self.request("POST", "/api/robot/install", {"kind": "pc"}, cookie, admin["csrf"])[1]["url"]
        self.assertEqual(self.raw_get("/" + url.split("/", 3)[3].replace("ufcinfo_robot.py", "ufcinfo-robot.user.js"))[0], 404)


if __name__ == "__main__":
    unittest.main()
