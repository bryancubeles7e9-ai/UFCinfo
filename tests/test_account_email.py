"""Account emails: confirming an address and resetting a forgotten password (Gmail is simulated)."""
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


class AccountEmailTests(unittest.TestCase):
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
        cls.env = mock.patch.dict(os.environ, {"SMTP_USER": "ufcinfo.web@example.test", "SMTP_PASSWORD": "abcd efgh ijkl mnop"})
        cls.env.start()
        cls.outbox = []
        cls.mail = mock.patch.object(server, "send_mail", side_effect=lambda to, purpose, name, link, language="es": cls.outbox.append(
            {"to": to, "purpose": purpose, "name": name, "link": link, "language": language}))
        cls.mail.start()

    @classmethod
    def tearDownClass(cls):
        cls.mail.stop()
        cls.env.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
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
        raw = response.read()
        body = json.loads(raw) if response.getheader("Content-Type", "").startswith("application/json") else raw
        cookie_set = response.getheader("Set-Cookie")
        conn.close()
        return response.status, body, cookie_set.split(";")[0] if cookie_set else None

    def register(self, username):
        status, data, cookie = self.request("POST", "/api/auth/register", {"username": username, "password": "first-password-123"})
        self.assertEqual(status, 201, data)
        return data, cookie

    def last_token(self, purpose):
        for _ in range(50):   # Reset emails leave in the background.
            mails = [m for m in self.outbox if m["purpose"] == purpose]
            if mails:
                return re.search(r"token=([\w-]+)", mails[-1]["link"])[1], mails[-1]
            time.sleep(0.05)
        self.fail("No email sent")

    def confirm(self, username, email):
        data, cookie = self.register(username)
        status, answer, _ = self.request("POST", "/api/me/email", {"email": email, "language": "en"}, cookie, data["csrf"])
        self.assertEqual((status, answer), (200, {"sent": True, "email": email.lower()}))
        token, mail = self.last_token("verify")
        self.assertEqual((mail["to"], mail["name"], mail["language"]), (email.lower(), username, "en"))
        self.assertTrue(mail["link"].startswith(self.origin + "/?cuenta=verificar&token="))
        status, answer, _ = self.request("POST", "/api/auth/email/verify", {"token": token})
        self.assertEqual((status, answer), (200, {"verified": True, "email": email.lower()}))
        return data, cookie

    def test_session_says_email_is_available(self):
        self.assertTrue(self.request("GET", "/api/auth/session")[1]["mailEnabled"])
        with mock.patch.dict(os.environ, {"SMTP_USER": "", "SMTP_PASSWORD": ""}):
            self.assertFalse(self.request("GET", "/api/auth/session")[1]["mailEnabled"])
            self.assertEqual(self.request("POST", "/api/auth/password/forgot", {"login": "nadie"})[0], 503)

    def test_confirm_email_then_reset_forgotten_password(self):
        self.outbox.clear()
        data, old_cookie = self.confirm("rocio", "Rocio@Example.test")
        session = self.request("GET", "/api/auth/session", cookie=old_cookie)[1]
        self.assertEqual(session["user"]["email"], "rocio@example.test")
        # The confirmation link is single-use.
        token, _ = self.last_token("verify")
        self.assertEqual(self.request("POST", "/api/auth/email/verify", {"token": token})[0], 410)
        # Forgotten password: by username or by email, same answer as for an unknown account.
        for login in ("rocio", "ROCIO@example.test", "no-existe", "nadie@example.test"):
            self.assertEqual(self.request("POST", "/api/auth/password/forgot", {"login": login})[1], {"sent": True})
        time.sleep(0.3)
        resets = [m for m in self.outbox if m["purpose"] == "reset"]
        self.assertEqual([m["to"] for m in resets], ["rocio@example.test", "rocio@example.test"])   # Only real accounts.
        token, mail = self.last_token("reset")
        self.assertTrue(mail["link"].startswith(self.origin + "/?cuenta=restablecer&token="))
        self.assertEqual(self.request("POST", "/api/auth/password/reset", {"token": token, "password": "corta"})[0], 400)
        status, answer, new_cookie = self.request("POST", "/api/auth/password/reset", {"token": token, "password": "new-password-4567"})
        self.assertEqual((status, answer["user"]["username"]), (200, "rocio"))
        # Signed in with the new password; the old one and the old sessions stop working; the link is spent.
        self.assertEqual(self.request("GET", "/api/auth/session", cookie=new_cookie)[1]["user"]["username"], "rocio")
        self.assertIsNone(self.request("GET", "/api/auth/session", cookie=old_cookie)[1]["user"])
        self.assertEqual(self.request("POST", "/api/auth/login", {"username": "rocio", "password": "first-password-123"})[0], 401)
        self.assertEqual(self.request("POST", "/api/auth/login", {"username": "rocio", "password": "new-password-4567"})[0], 200)
        self.assertEqual(self.request("POST", "/api/auth/password/reset", {"token": token, "password": "otra-password-7890"})[0], 410)

    def test_unconfirmed_email_gets_no_reset_and_links_expire(self):
        self.outbox.clear()
        data, cookie = self.register("sergio")
        self.request("POST", "/api/me/email", {"email": "sergio@example.test"}, cookie, data["csrf"])
        self.request("POST", "/api/auth/password/forgot", {"login": "sergio@example.test"})
        time.sleep(0.3)
        self.assertEqual([m["purpose"] for m in self.outbox], ["verify"])   # Not confirmed yet: no reset email.
        token, _ = self.last_token("verify")
        with self.database.connect() as db:
            db.execute("UPDATE email_tokens SET expires_at=1")
        self.assertEqual(self.request("POST", "/api/auth/email/verify", {"token": token})[0], 410)
        self.assertEqual(self.request("POST", "/api/auth/email/verify", {"token": "x" * 43})[0], 410)

    def test_email_confirmed_elsewhere_and_bad_requests(self):
        self.confirm("tomas", "tomas@example.test")
        data, cookie = self.register("tomas_bis")
        self.assertEqual(self.request("POST", "/api/me/email", {"email": "tomas@example.test"}, cookie, data["csrf"])[0], 409)
        self.assertEqual(self.request("POST", "/api/me/email", {"email": "no es un email"}, cookie, data["csrf"])[0], 400)
        self.assertEqual(self.request("POST", "/api/me/email", {"email": "x@example.test"}, cookie)[0], 403)   # CSRF.
        self.assertEqual(self.request("POST", "/api/me/email", {"email": "x@example.test"})[0], 401)           # Signed out.

    def test_gmail_failure_is_reported_for_confirmation(self):
        data, cookie = self.register("ursula")
        with mock.patch.object(server, "send_mail", side_effect=OSError("smtp down")):
            status, answer, _ = self.request("POST", "/api/me/email", {"email": "ursula@example.test"}, cookie, data["csrf"])
        self.assertEqual(status, 502)
        self.assertIn("No se pudo enviar", answer["error"])


class GmailMessageTests(unittest.TestCase):
    def test_message_sent_through_gmail(self):
        sent = {}

        class FakeSMTP:
            def __init__(self, host, port, timeout):
                sent["server"] = (host, port)
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def starttls(self):
                sent["tls"] = True
            def login(self, user, password):
                sent["login"] = (user, password)
            def send_message(self, message):
                sent["message"] = message

        with mock.patch.dict(os.environ, {"SMTP_USER": "ufcinfo.web@gmail.com", "SMTP_PASSWORD": "abcd efgh ijkl mnop"}), mock.patch.object(server.smtplib, "SMTP", FakeSMTP):
            server.send_mail("ana@example.test", "reset", "ana", "https://ufcinfo.onrender.com/?cuenta=restablecer&token=abc", "ca")
        self.assertEqual(sent["server"], ("smtp.gmail.com", 587))
        self.assertTrue(sent["tls"])
        self.assertEqual(sent["login"], ("ufcinfo.web@gmail.com", "abcdefghijklmnop"))   # Spaces of the app password removed.
        message = sent["message"]
        self.assertEqual(message["To"], "ana@example.test")
        self.assertEqual(message["From"], "CageInfo <ufcinfo.web@gmail.com>")
        self.assertEqual(message["Subject"], "Canvia la contrasenya de CageInfo")
        self.assertIn("https://ufcinfo.onrender.com/?cuenta=restablecer&token=abc", message.get_content())


if __name__ == "__main__":
    unittest.main()
