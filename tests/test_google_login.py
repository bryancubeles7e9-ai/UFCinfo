"""«Continuar con Google»: sign-up with a chosen name, sign-in, linking, same-email merge and the safety checks.

Google itself is simulated: google_identity is replaced by a function that returns the identity of the code."""
import http.client
import json
import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

import server
from server import Database, fighter_ids, make_handler

IDENTITIES = {
    "code-ana": {"sub": "g-ana", "email": "ana@example.test", "name": "Ana"},
    "code-bea": {"sub": "g-bea", "email": "bea@example.test", "name": "Bea"},
    "code-otra": {"sub": "g-otra", "email": "otra@example.test", "name": "Otra"},
    "code-mismo-email": {"sub": "g-nuevo", "email": "carla@example.test", "name": "Carla"},
}


class GoogleLoginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.database = Database(Path(cls.directory.name) / "accounts.sqlite3")
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(cls.database, "http://127.0.0.1:1", fighter_ids()))
        cls.port = cls.server.server_port
        cls.origin = f"http://127.0.0.1:{cls.port}"
        cls.server.RequestHandlerClass = make_handler(cls.database, cls.origin, fighter_ids())
        cls.server.RequestHandlerClass.log_message = lambda *args: None
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.env = mock.patch.dict(os.environ, {"GOOGLE_CLIENT_ID": "client-test", "GOOGLE_CLIENT_SECRET": "secret-test"})
        cls.env.start()
        cls.google_patch = mock.patch.object(server, "google_identity", side_effect=lambda code, *_: dict(IDENTITIES[code]))
        cls.google_patch.start()

    @classmethod
    def tearDownClass(cls):
        cls.google_patch.stop()
        cls.env.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.directory.cleanup()

    def request(self, method, path, data=None, cookies=None, csrf=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Origin": self.origin, "Host": f"127.0.0.1:{self.port}"}
        if cookies:
            headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items() if v)
        if csrf:
            headers["X-Octagon-CSRF"] = csrf
        payload = json.dumps(data) if data is not None else None
        if payload:
            headers["Content-Type"] = "application/json"
        conn.request(method, path, payload, headers)
        response = conn.getresponse()
        raw = response.read()
        body = json.loads(raw) if response.getheader("Content-Type", "").startswith("application/json") else raw
        cookies_set = {}
        for header, value in response.getheaders():
            if header.lower() == "set-cookie":
                name, _, rest = value.partition("=")
                cookies_set[name] = rest.split(";")[0]
        result = (response.status, body, response.getheader("Location"), cookies_set)
        conn.close()
        return result

    def google(self, code, cookies=None, link=False):
        """Start → Google → callback; returns the final redirect and the browser's cookies."""
        cookies = dict(cookies or {})
        status, _, location, set_cookies = self.request("GET", "/api/auth/google/start" + ("?link=1" if link else ""), cookies=cookies)
        self.assertEqual(status, 302)
        if not location.startswith(server.GOOGLE_AUTH):
            return location, cookies
        params = parse_qs(urlsplit(location).query)
        self.assertEqual(params["redirect_uri"], [self.origin + "/api/auth/google/callback"])
        self.assertEqual(params["scope"], ["openid email profile"])
        cookies.update(set_cookies)
        status, _, location, set_cookies = self.request("GET", f"/api/auth/google/callback?state={params['state'][0]}&code={code}", cookies=cookies)
        self.assertEqual(status, 302)
        cookies.update(set_cookies)
        return location, cookies

    def session(self, cookies):
        return self.request("GET", "/api/auth/session", cookies=cookies)[1]

    def test_new_person_chooses_a_name_then_signs_in_again(self):
        location, cookies = self.google("code-ana")
        self.assertEqual(location, "/?cuenta=google-nombre")
        status, pending, _, _ = self.request("GET", "/api/auth/google/pending", cookies=cookies)
        self.assertEqual((status, pending), (200, {"email": "ana@example.test", "suggested": "ana"}))
        status, data, _, set_cookies = self.request("POST", "/api/auth/google/complete", {"username": "AnaFan", "favorites": ["topuria"]}, cookies=cookies)
        self.assertEqual(status, 201, data)
        self.assertEqual(data["user"]["username"], "anafan")
        self.assertEqual((data["user"]["google"], data["user"]["hasPassword"], data["user"]["email"]), (True, False, "ana@example.test"))
        self.assertEqual(data["favorites"], ["topuria"])
        cookies.update(set_cookies)
        self.assertEqual(self.session(cookies)["user"]["username"], "anafan")
        # The pending sign-up is single-use.
        self.assertEqual(self.request("POST", "/api/auth/google/complete", {"username": "otra"}, cookies=cookies)[0], 404)
        # Next time, Google signs straight in; a password cannot open an account created with Google.
        location, again = self.google("code-ana")
        self.assertEqual(location, "/?cuenta=google-ok")
        self.assertEqual(self.session(again)["user"]["username"], "anafan")
        status, data, _, _ = self.request("POST", "/api/auth/login", {"username": "anafan", "password": "cualquier-contrasena-larga"})
        self.assertEqual(status, 401)
        self.assertIn("Google", data["error"])
        # Deleting an account without a password: typing the username confirms it.
        user = self.session(again)
        status, data, _, _ = self.request("POST", "/api/me/delete", {"confirm": "otro"}, cookies=again, csrf=user["csrf"])
        self.assertEqual(status, 400)
        status, data, _, _ = self.request("POST", "/api/me/delete", {"confirm": "anafan"}, cookies=again, csrf=user["csrf"])
        self.assertEqual((status, data["deleted"]), (200, True))

    def test_taken_name_is_refused_and_can_be_retried(self):
        status, _, _, set_cookies = self.request("POST", "/api/auth/register", {"username": "ocupado", "password": "testing-password-12345"})
        self.assertEqual(status, 201)
        _, cookies = self.google("code-bea")
        status, data, _, _ = self.request("POST", "/api/auth/google/complete", {"username": "ocupado"}, cookies=cookies)
        self.assertEqual(status, 409)
        status, data, _, _ = self.request("POST", "/api/auth/google/complete", {"username": "bea_2"}, cookies=cookies)
        self.assertEqual(status, 201, data)

    def test_linking_an_existing_account_and_merging_by_verified_email(self):
        status, _, _, set_cookies = self.request("POST", "/api/auth/register", {"username": "carla", "password": "testing-password-12345"})
        cookies = dict(set_cookies)
        location, cookies = self.google("code-otra", cookies, link=True)
        self.assertEqual(location, "/?cuenta=google-vinculado")
        user = self.session(cookies)["user"]
        self.assertEqual((user["username"], user["google"], user["hasPassword"], user["email"]), ("carla", True, True, "otra@example.test"))
        # That Google account now opens «carla»; the password still works too.
        location, fresh = self.google("code-otra")
        self.assertEqual((location, self.session(fresh)["user"]["username"]), ("/?cuenta=google-ok", "carla"))
        self.assertEqual(self.request("POST", "/api/auth/login", {"username": "carla", "password": "testing-password-12345"})[0], 200)
        # Another account cannot take a Google account that is already linked.
        status, _, _, other = self.request("POST", "/api/auth/register", {"username": "dani", "password": "testing-password-12345"})
        location, _ = self.google("code-otra", dict(other), link=True)
        self.assertEqual(location, "/?cuenta=google-en-uso")
        # A different Google account with the same verified email as an account signs into it.
        with self.database.connect() as db:
            db.execute("UPDATE users SET email='carla@example.test', email_verified=1 WHERE username='dani'")
        location, merged = self.google("code-mismo-email")
        self.assertEqual((location, self.session(merged)["user"]["username"]), ("/?cuenta=google-ok", "dani"))

    def test_state_must_match_this_browser(self):
        status, _, location, set_cookies = self.request("GET", "/api/auth/google/start")
        state = parse_qs(urlsplit(location).query)["state"][0]
        # Without the browser's cookie (a forged link), or with a made-up state, nothing happens.
        self.assertEqual(self.request("GET", f"/api/auth/google/callback?state={state}&code=code-ana")[2], "/?cuenta=google-error")
        self.assertEqual(self.request("GET", "/api/auth/google/callback?state=inventado&code=code-ana", cookies={server.OAUTH_COOKIE: "inventado"})[2], "/?cuenta=google-error")
        # The state is single-use: it was consumed by the first (rejected) attempt only if the cookie matched.
        status, _, location, _ = self.request("GET", f"/api/auth/google/callback?state={state}&error=access_denied", cookies=dict(set_cookies))
        self.assertEqual(location, "/?cuenta=google-cancelado")
        self.assertEqual(self.request("GET", f"/api/auth/google/callback?state={state}&code=code-ana", cookies=dict(set_cookies))[2], "/?cuenta=google-error")

    def test_without_google_settings_it_is_off(self):
        with mock.patch.dict(os.environ, {"GOOGLE_CLIENT_ID": "", "GOOGLE_CLIENT_SECRET": ""}):
            self.assertFalse(self.session({})["googleEnabled"])
            self.assertEqual(self.request("GET", "/api/auth/google/start")[2], "/?cuenta=google-no-disponible")
        self.assertTrue(self.session({})["googleEnabled"])


class GoogleTokenTests(unittest.TestCase):
    """The ID token's claims are checked even though it comes straight from Google."""
    def identity(self, claims):
        import base64
        payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
        answer = mock.MagicMock()
        answer.__enter__.return_value = answer
        answer.read.return_value = json.dumps({"id_token": f"head.{payload}.sig"}).encode()
        with mock.patch.object(server, "urlopen", return_value=answer), mock.patch.object(server.json, "load", side_effect=lambda r: json.loads(r.read())):
            return server.google_identity("code", "https://x/cb", ("client-test", "secret"), now=1000)

    def test_claims(self):
        good = {"iss": "https://accounts.google.com", "aud": "client-test", "exp": 2000, "sub": "1", "email": "Ana@Example.test", "email_verified": True}
        self.assertEqual(self.identity(good), {"sub": "1", "email": "ana@example.test", "name": ""})
        for bad in ({"aud": "otro"}, {"iss": "https://evil.test"}, {"exp": 10}, {"email_verified": False}, {"sub": ""}):
            with self.assertRaises(ValueError, msg=bad):
                self.identity({**good, **bad})


if __name__ == "__main__":
    unittest.main()
