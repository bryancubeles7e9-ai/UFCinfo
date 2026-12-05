"""Live panel: only LIVE_ADMINS accounts mark results of a live card; everyone receives them, marked ones first."""
from datetime import datetime, timedelta, timezone
import http.client
import json
import os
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
        cls.env = mock.patch.dict(os.environ, {"LIVE_ADMINS": "Paco, otra"})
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


if __name__ == "__main__":
    unittest.main()
