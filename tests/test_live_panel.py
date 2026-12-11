"""Live results robot: only LIVE_ADMINS accounts install it; its key sends results of a live card; everyone receives them."""
from datetime import datetime, timedelta, timezone
import http.client
import json
import os
import re
import tempfile
import threading
import time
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
        cls.events_file = events
        start = datetime.now(timezone.utc) + timedelta(hours=1)
        past = datetime.now(timezone.utc) - timedelta(days=2)
        events.write_text(json.dumps({"events": [{"id": "ufc-335", "type": "official", "status": "scheduled", "date": start.isoformat(),
            "bouts": [{"red": "Charles Oliveira", "blue": "Diego Lopes"}, {"red": "Roque Conceicao", "blue": "Nilson Rojas"}]},
            # Two days ago, official results still to come.
            {"id": "ufc-fn-past", "type": "official", "status": "scheduled", "date": past.isoformat(),
             "bouts": [{"red": "Israel Adesanya", "blue": "Roman Kopylov"}]}]}))
        cls.reads = []
        def official(slug):   # UFC.com shows nothing yet (as during a real card).
            cls.reads.append(slug)
            return "<html></html>"
        cls.live = mock.patch.object(server, "LiveResults", lambda _: live_results.LiveResults(events, read=official))
        cls.live.start()
        cls.env = mock.patch.dict(os.environ, {"LIVE_ADMINS": "Paco, otra, paco2, otra2, otra3"})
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
        self.assertIn('"""Robot de resultados en directo de CageInfo para tu PC', program)
        pc_key = re.search(r'^KEY = "([^"]+)"', program, re.M)[1]
        compile(program, "ufcinfo_robot.py", "exec")
        self.assertNotEqual(pc_key, browser_key)
        self.assertEqual(self.robot_send(pc_key, [])[0], 200, "PC key works")
        self.assertEqual(self.robot_send(browser_key, [])[0], 200, "Installing the PC robot keeps the browser key")
        # A .user.js link cannot download the PC program (and the other way round).
        url = self.request("POST", "/api/robot/install", {"kind": "pc"}, cookie, admin["csrf"])[1]["url"]
        self.assertEqual(self.raw_get("/" + url.split("/", 3)[3].replace("ufcinfo_robot.py", "ufcinfo-robot.user.js"))[0], 404)


    def robot_call(self, key, path, data=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("POST" if data is not None else "GET", path, json.dumps(data) if data is not None else None,
                     {"Content-Type": "application/json", "X-UFCinfo-Robot": key})
        response = conn.getresponse()
        body = response.read()
        conn.close()
        return response.status, body

    def pc_key(self, cookie, csrf):
        url = self.request("POST", "/api/robot/install", {"kind": "pc"}, cookie, csrf)[1]["url"]
        return re.search(r'^KEY = "([^"]+)"', self.raw_get("/" + url.split("/", 3)[3])[1], re.M)[1]

    def test_robots_report_and_appear_in_the_panel(self):
        admin, cookie = self.account("Paco")
        key = self.pc_key(cookie, admin["csrf"])
        status, body = self.robot_call(key, "/api/robot/heartbeat", {"robot": "Casa <PC>", "version": 1, "state": "esperando",
            "detail": "Próxima velada: UFC 335", "event": "ufc-335", "check": {"ok": True, "detail": "Página de UFC.com leída: 2 de 2 combates"}})
        self.assertEqual(status, 200, body)
        self.assertEqual(json.loads(body)["version"], server.ROBOT_PC_VERSION, "The answer says the latest version")
        self.robot_call(key, "/api/robot/heartbeat", {"robot": "Servidor", "version": server.ROBOT_PC_VERSION, "state": "error", "detail": "x" * 500})
        self.robot_send(key, [{"red": "Charles Oliveira", "blue": "Diego Lopes", "winner": "Diego Lopes"}])   # No name: «PC».
        status, data, _ = self.request("GET", "/api/robot/status", cookie=cookie)
        self.assertEqual(status, 200, data)
        robots = {r["name"]: r for r in data["robots"]}
        self.assertEqual(set(robots), {"Casa PC", "Servidor", "PC"}, "One row per robot name, without markup")
        casa = robots["Casa PC"]
        self.assertEqual((casa["kind"], casa["version"], casa["state"], casa["event"], casa["keyCurrent"]), ("pc", 1, "esperando", "ufc-335", True))
        self.assertEqual(casa["check"]["ok"], True)
        self.assertEqual(len(robots["Servidor"]["detail"]), 200, "Details are cut")
        self.assertIsNotNone(robots["PC"]["lastSent"])
        self.assertEqual(data["latestVersion"], server.ROBOT_PC_VERSION)
        # A new PC download: the robots with the old key are marked, and their key no longer works.
        new_key = self.pc_key(cookie, admin["csrf"])
        robots = {r["name"]: r for r in self.request("GET", "/api/robot/status", cookie=cookie)[1]["robots"]}
        self.assertFalse(robots["Casa PC"]["keyCurrent"])
        self.assertEqual(self.robot_call(key, "/api/robot/heartbeat", {"state": "esperando"})[0], 401)
        self.robot_call(new_key, "/api/robot/heartbeat", {"robot": "Casa PC", "state": "esperando"})
        robots = {r["name"]: r for r in self.request("GET", "/api/robot/status", cookie=cookie)[1]["robots"]}
        self.assertTrue(robots["Casa PC"]["keyCurrent"], "Once updated, the robot is current again")

    def test_check_now_reaches_the_robot_on_its_next_contact(self):
        with mock.patch.dict(os.environ, {"LIVE_ADMINS": os.environ["LIVE_ADMINS"] + ", paco4"}):
            admin, cookie = self.account("paco4")
            self.assertEqual(self.request("POST", "/api/robot/check-now", {}, cookie, admin["csrf"])[0], 404, "No PC robot yet")
            key = self.pc_key(cookie, admin["csrf"])
            hello = {"robot": "Salon", "version": server.ROBOT_PC_VERSION, "state": "esperando"}
            with mock.patch("builtins.print") as printed:
                self.assertFalse(json.loads(self.robot_call(key, "/api/robot/heartbeat", hello)[1])["checkNow"])
                self.robot_call(key, "/api/robot/heartbeat", hello)
            # Render's logs show when a robot starts or updates (once, not on every heartbeat), never its key.
            lines = [c.args[0] for c in printed.call_args_list if c.args and str(c.args[0]).startswith("robot_version ")]
            self.assertEqual(len(lines), 1, lines)
            self.assertIn(f'"version": {server.ROBOT_PC_VERSION}', lines[0])
            self.assertNotIn(key, lines[0])
            self.assertEqual(self.request("POST", "/api/robot/check-now", {}, cookie, "wrong")[0], 403)
            status, data, _ = self.request("POST", "/api/robot/check-now", {}, cookie, admin["csrf"])
            self.assertEqual(status, 200, data)
            self.assertTrue(data["robots"][0]["checkRequested"])
            self.assertTrue(json.loads(self.robot_call(key, "/api/robot/heartbeat", hello)[1])["checkNow"], "The robot is told to check")
            # The robot reports its check: the request is done.
            done = {**hello, "check": {"ok": True, "detail": "Página de UFC.com leída: 2 de 2 combates"}}
            with mock.patch("builtins.print") as printed:
                self.assertFalse(json.loads(self.robot_call(key, "/api/robot/heartbeat", done)[1])["checkNow"])
            self.assertTrue(any(str(c.args[0]).startswith('robot_check {"kind": "pc", "ok": true}') for c in printed.call_args_list if c.args))
            self.assertFalse(self.request("GET", "/api/robot/status", cookie=cookie)[1]["robots"][0]["checkRequested"])
        _, other = self.account("curioso2")
        self.assertEqual(self.request("POST", "/api/robot/check-now", {}, other, "x")[0], 403)

    def test_robot_details_restart_and_forget(self):
        with mock.patch.dict(os.environ, {"LIVE_ADMINS": os.environ["LIVE_ADMINS"] + ", robotero9"}):
            admin, cookie = self.account("robotero9")
            key = self.pc_key(cookie, admin["csrf"])
            system = {"os": "Ubuntu 24.04.1 LTS", "python": "3.12.3", "playwright": "1.49.0", "service": "systemd",
                      "memFree": 3100, "memTotal": 3900, "diskFree": 30000, "diskTotal": 39000, "uptime": 600, "hostUptime": 9000,
                      "key": "should not be kept", "memTotal2": "<b>"}
            hello = {"robot": "vps-1", "version": server.ROBOT_PC_VERSION, "state": "esperando", "system": system,
                     "log": [f"line {n}" for n in range(30)]}
            self.assertFalse(json.loads(self.robot_call(key, "/api/robot/heartbeat", hello)[1])["restart"])
            robot = self.request("GET", "/api/robot/status", cookie=cookie)[1]["robots"][0]
            self.assertEqual(robot["system"]["os"], "Ubuntu 24.04.1 LTS")
            self.assertEqual(robot["system"]["memTotal"], 3900)
            self.assertNotIn("key", robot["system"])
            self.assertNotIn("memTotal2", robot["system"])
            self.assertEqual(robot["log"], [f"line {n}" for n in range(15, 30)], "Only the last 15 lines")
            self.assertEqual(robot["address"], "127.0.0.1", "The server's address, to reach it")
            self.assertEqual(robot["availability"]["day"], 100, "Counted from its first report")
            self.assertEqual(len(robot["availability"]["strip"]), 48)
            self.assertIsNone(robot["availability"]["strip"][0], "Before its first report")
            self.robot_call(key, "/api/robot/heartbeat", {**hello, "check": {"ok": True, "detail": "13 de 13", "seconds": 2.4}})
            self.assertEqual(self.request("GET", "/api/robot/status", cookie=cookie)[1]["robots"][0]["checkSeconds"], 2.4)
            # «Reiniciar»: the robot is told on its next contact, until it starts again.
            self.assertEqual(self.request("POST", "/api/robot/restart", {"name": "vps-1"}, cookie, "wrong")[0], 403)
            self.assertEqual(self.request("POST", "/api/robot/restart", {"name": "otro"}, cookie, admin["csrf"])[0], 404)
            status, data, _ = self.request("POST", "/api/robot/restart", {"name": "vps-1"}, cookie, admin["csrf"])
            self.assertEqual(status, 200, data)
            self.assertTrue(data["robots"][0]["restartRequested"])
            with self.database.connect() as db:   # Asked a minute ago.
                db.execute("UPDATE robot_status SET restart_requested=restart_requested-60 WHERE name='vps-1'")
            self.assertTrue(json.loads(self.robot_call(key, "/api/robot/heartbeat", hello)[1])["restart"])
            started = {**hello, "system": {**system, "uptime": 5}}
            self.assertFalse(json.loads(self.robot_call(key, "/api/robot/heartbeat", started)[1])["restart"], "Restarted: done")
            # «Quitar de la lista».
            status, data, _ = self.request("POST", "/api/robot/forget", {"name": "vps-1"}, cookie, admin["csrf"])
            self.assertEqual((status, data["robots"]), (200, []))
        _, other = self.account("miron9")
        self.assertEqual(self.request("POST", "/api/robot/restart", {"name": "vps-1"}, other, "x")[0], 403)

    def test_two_computers_with_the_same_robot_name_stay_apart(self):
        # A friend got the owner's folder, name file included: both robots say «Salon».
        with mock.patch.dict(os.environ, {"LIVE_ADMINS": os.environ["LIVE_ADMINS"] + ", paco5"}):
            admin, cookie = self.account("paco5")
            key = self.pc_key(cookie, admin["csrf"])
            old = {"robot": "Salon", "version": 4, "state": "esperando"}
            self.robot_call(key, "/api/robot/heartbeat", old)   # Before version 5: no computer given.
            mine = {**old, "version": 5, "machine": "a" * 16, "computer": "CASA"}
            friend = {**old, "version": 5, "machine": "b" * 16, "computer": "DESKTOP-AMIGO"}
            for _ in range(2):
                self.robot_call(key, "/api/robot/heartbeat", mine)
                self.robot_call(key, "/api/robot/heartbeat", friend)
            names = sorted(r["name"] for r in self.request("GET", "/api/robot/status", cookie=cookie)[1]["robots"])
            self.assertEqual(names, ["Salon", "Salon · DESKTOP-AMIGO"])
            # A different name is never changed, and a bad identifier is ignored.
            self.robot_call(key, "/api/robot/heartbeat", {**friend, "robot": "Oficina", "machine": "c" * 16})
            self.robot_call(key, "/api/robot/heartbeat", {**old, "robot": "Salon", "machine": "no-hex"})
            names = sorted(r["name"] for r in self.request("GET", "/api/robot/status", cookie=cookie)[1]["robots"])
            self.assertEqual(names, ["Oficina", "Salon", "Salon · DESKTOP-AMIGO"])

    def test_robot_with_a_replaced_key_shows_in_the_panel(self):
        # Ayer: a friend got the first file, then the owner downloaded another one (the friend's key stopped working).
        with mock.patch.dict(os.environ, {"LIVE_ADMINS": os.environ["LIVE_ADMINS"] + ", paco6"}):
            admin, cookie = self.account("paco6")
            first = self.pc_key(cookie, admin["csrf"])
            second = self.pc_key(cookie, admin["csrf"])
            with mock.patch("builtins.print"):
                status, _ = self.robot_call(first, "/api/robot/heartbeat", {"robot": "DESKTOP-AMIGO", "version": 4})
            self.assertEqual(status, 401)
            self.assertEqual(self.robot_call("clave-inventada-" + "x" * 30, "/api/robot/heartbeat", {"robot": "Nadie"})[0], 401)
            self.assertEqual(self.robot_call(first, "/api/robot/update")[0], 401, "A GET with an old key is noted too, without a body")
            data = self.request("GET", "/api/robot/status", cookie=cookie)[1]
            self.assertEqual(sorted(r["name"] for r in data["rejected"]), ["DESKTOP-AMIGO", "PC"], data["rejected"])
            self.assertIn("nextCard", data)
            # Once it gets the current file, the warning goes away.
            self.robot_call(second, "/api/robot/heartbeat", {"robot": "DESKTOP-AMIGO", "version": 5})
            data = self.request("GET", "/api/robot/status", cookie=cookie)[1]
            self.assertEqual([r["name"] for r in data["rejected"]], ["PC"])
            self.assertEqual([r["name"] for r in data["robots"]], ["DESKTOP-AMIGO"])
        # Another account never sees them.
        _, other = self.account("curioso6")
        self.assertEqual(self.request("GET", "/api/robot/status", cookie=other)[0], 403)

    def test_test_email_goes_to_the_confirmed_address(self):
        with mock.patch.dict(os.environ, {"LIVE_ADMINS": os.environ["LIVE_ADMINS"] + ", paco7"}):
            admin, cookie = self.account("paco7")
            status, data, _ = self.request("POST", "/api/robot/test-email", {}, cookie, admin["csrf"])
            self.assertEqual(status, 400, "Without a confirmed email")
            self.assertIn("correo confirmado", data["error"])
            with self.database.connect() as db:
                db.execute("UPDATE users SET email='paco7@example.test', email_verified=1 WHERE username='paco7'")
            with mock.patch.object(server, "send_notice") as send:
                status, data, _ = self.request("POST", "/api/robot/test-email", {}, cookie, admin["csrf"])
                self.assertEqual(status, 200, data)
                self.assertEqual(send.call_args.args[0], "paco7@example.test")
                self.assertEqual(self.request("POST", "/api/robot/test-email", {}, cookie, admin["csrf"])[0], 429, "One a minute")
            self.assertEqual(self.request("POST", "/api/robot/test-email", {}, cookie, "mal")[0], 403)
        _, other = self.account("curioso7")
        self.assertEqual(self.request("POST", "/api/robot/test-email", {}, other, "x")[0], 403)

    def test_pc_robot_downloads_its_update_with_the_same_key(self):
        admin, cookie = self.account("otra2")
        key = self.pc_key(cookie, admin["csrf"])
        status, program = self.robot_call(key, "/api/robot/update")
        self.assertEqual(status, 200)
        program = program.decode()
        self.assertEqual(re.search(r'^KEY = "([^"]+)"', program, re.M)[1], key)
        self.assertIn(f"VERSION = {server.ROBOT_PC_VERSION}", program)
        compile(program, "ufcinfo_robot.py", "exec")
        self.assertEqual(self.robot_call("wrong-key", "/api/robot/update")[0], 401)
        url = self.request("POST", "/api/robot/install", {}, cookie, admin["csrf"])[1]["url"]
        browser_key = re.search(r'const KEY = "([^"]+)"', self.raw_get("/" + url.split("/", 3)[3])[1])[1]
        self.assertEqual(self.robot_call(browser_key, "/api/robot/update")[0], 404, "Only the PC robot updates itself")

    def test_robot_panel_is_for_live_admins_and_accounts_with_robots_can_be_deleted(self):
        user, cookie = self.account("mirona")
        self.assertEqual(self.request("GET", "/api/robot/status", cookie=cookie)[0], 403)
        self.assertEqual(self.request("GET", "/api/robot/status")[0], 401)
        admin, cookie = self.account("otra3")
        key = self.pc_key(cookie, admin["csrf"])
        self.robot_call(key, "/api/robot/heartbeat", {"robot": "Casa", "state": "esperando"})
        status, data, _ = self.request("POST", "/api/me/delete", {"password": "first-password-123"}, cookie, admin["csrf"])
        self.assertEqual(status, 200, data)
        self.assertEqual(self.robot_call(key, "/api/robot/heartbeat", {"state": "esperando"})[0], 401)


    def test_robot_results_stay_provisional_until_official_and_are_compared(self):
        admin, cookie = self.account("paco3")
        with mock.patch.dict(os.environ, {"LIVE_ADMINS": "Paco, otra, paco2, otra2, otra3, paco3"}):
            key = self.pc_key(cookie, admin["csrf"])
            # Saved during the card (as the robot did then).
            server_db = self.database
            with server_db.connect() as db:
                db.execute("INSERT INTO live_marks VALUES (?,?,?,?,?,?,?,?,?,?)", ("ufc-fn-past", server.bout_pair("Israel Adesanya", "Roman Kopylov"),
                           "Israel Adesanya", "Roman Kopylov", "Roman Kopylov", None, "Decision - Unanimous", "5", 0, "robot"))
            status, data, _ = self.request("GET", "/api/live-results?event=ufc-fn-past")
            self.assertEqual(status, 200, data)
            self.assertTrue(data["provisional"])
            self.assertEqual([(r["red"], r["winner"]) for r in data["results"]], [("Israel Adesanya", "Roman Kopylov")])
            self.assertEqual(self.robot_send(key, [], event="ufc-fn-past")[0], 404, "The robot cannot send once the day is over")
            # The official results arrive and agree, except for the round.
            feed = json.loads(self.events_file.read_text())
            past = feed["events"][1]
            past.update(status="completed", bouts=[{"red": "Israel Adesanya", "blue": "Roman Kopylov", "winner": "Roman Kopylov", "method": "Decision - Unanimous", "round": "5"}])
            self.events_file.write_text(json.dumps(feed))
            os.utime(self.events_file, (time.time() + 5, time.time() + 5))
            self.assertEqual(self.request("GET", "/api/live-results?event=ufc-fn-past")[0], 404, "Official results replace the provisional ones")
            comparison = next(c for c in self.request("GET", "/api/robot/status", cookie=cookie)[1]["comparisons"] if c["event"] == "ufc-fn-past")
            self.assertEqual((comparison["matched"], comparison["total"], comparison["differences"]), (1, 1, []))
            past["bouts"][0]["round"] = "3"
            self.events_file.write_text(json.dumps(feed))
            os.utime(self.events_file, (time.time() + 10, time.time() + 10))
            comparison = next(c for c in self.request("GET", "/api/robot/status", cookie=cookie)[1]["comparisons"] if c["event"] == "ufc-fn-past")
            self.assertEqual(comparison["differences"], [{"red": "Israel Adesanya", "blue": "Roman Kopylov", "robot": "Roman Kopylov (R5)", "official": "Roman Kopylov (R3)"}])


if __name__ == "__main__":
    unittest.main()
