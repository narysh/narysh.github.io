import time
import unittest
from unittest.mock import patch
from urllib.error import URLError
from urllib.parse import parse_qs, urlparse

from app import create_app


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(config={
            "TESTING": True, "SECRET_KEY": "test-only-key",
            "YANDEX_CLIENT_ID": "test-client", "YANDEX_CLIENT_SECRET": "test-secret",
            "YANDEX_REDIRECT_URI": "http://localhost/auth/yandex/callback",
        })
        self.client = self.app.test_client()

    def start_login(self, suffix=""):
        response = self.client.get("/auth/yandex" + suffix)
        self.assertEqual(response.status_code, 302)
        url = urlparse(response.location)
        self.assertEqual(url.netloc, "oauth.yandex.ru")
        query = parse_qs(url.query)
        self.assertEqual(query["code_challenge_method"], ["S256"])
        self.assertNotIn("test-secret", response.location)
        return query["state"][0]

    def test_guest_session_is_not_cached(self):
        response = self.client.get("/api/session")
        self.assertIsNone(response.json["user"])
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    @patch("app.oauth_json")
    def test_invalid_or_expired_state_never_contacts_provider(self, remote):
        self.client.get("/auth/yandex/callback?code=code&state=fake")
        self.start_login()
        self.assertEqual(self.client.get("/auth/yandex/callback?code=x&state=wrong").status_code, 400)
        state = self.start_login()
        with self.client.session_transaction() as session:
            pending = session["oauth"]
            pending["created"] = time.time() - 601
            session["oauth"] = pending
        self.assertEqual(self.client.get("/auth/yandex/callback", query_string={"code": "x", "state": state}).status_code, 400)
        remote.assert_not_called()

    @patch("app.oauth_json")
    def test_login_logout_and_callback_replay(self, remote):
        remote.side_effect = [{"access_token": "private-test-token"},
                              {"id": "42", "display_name": "Test User", "login": "test"}]
        state = self.start_login("?lang=en")
        callback = "/auth/yandex/callback?code=example&state=" + state
        response = self.client.get(callback)
        self.assertEqual(response.location, "/magic?lang=en")
        account = self.client.get("/api/session").json
        self.assertEqual(account["user"], {"id": "42", "name": "Test User", "provider": "yandex"})
        with self.client.session_transaction() as session:
            self.assertNotIn("private-test-token", str(dict(session)))
            self.assertNotIn("oauth", session)
        self.assertEqual(self.client.get(callback).status_code, 400)
        self.assertEqual(self.client.post("/auth/logout").status_code, 403)
        self.assertEqual(self.client.get("/auth/logout").status_code, 405)
        response = self.client.post("/auth/logout", headers={"X-CSRF-Token": account["csrf"]})
        self.assertEqual(response.status_code, 204)
        self.assertIsNone(self.client.get("/api/session").json["user"])

    @patch("app.oauth_json")
    def test_cancelled_and_failed_login(self, remote):
        state = self.start_login()
        response = self.client.get("/auth/yandex/callback", query_string={"error": "access_denied", "state": state})
        self.assertIn("auth_error=cancelled", response.location)
        remote.assert_not_called()
        state = self.start_login()
        remote.side_effect = URLError("offline")
        response = self.client.get("/auth/yandex/callback", query_string={"code": "x", "state": state})
        self.assertIn("auth_error=unavailable", response.location)
        self.assertIsNone(self.client.get("/api/session").json["user"])

    def test_missing_configuration(self):
        self.app.config["YANDEX_CLIENT_SECRET"] = None
        self.assertEqual(self.client.get("/auth/yandex").status_code, 503)
