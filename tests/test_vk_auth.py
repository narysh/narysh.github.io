import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from app import create_app


class VKAuthTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(config={
            "TESTING": True, "SECRET_KEY": "test-only-key",
            "VK_CLIENT_ID": "123", "VK_REDIRECT_URI": "http://localhost/auth/vk/callback",
            "YANDEX_CLIENT_ID": "yandex", "YANDEX_CLIENT_SECRET": "test-secret",
            "YANDEX_REDIRECT_URI": "http://localhost/auth/yandex/callback",
        })
        self.client = self.app.test_client()

    def start(self):
        response = self.client.get("/auth/vk?lang=en")
        self.assertEqual(response.status_code, 302)
        url = urlparse(response.location)
        self.assertEqual(url.netloc, "id.vk.ru")
        query = parse_qs(url.query)
        self.assertEqual(query["code_challenge_method"], ["s256"])
        self.assertNotIn("scope", query)
        return query["state"][0]

    @patch("app.oauth_json")
    def test_vk_login_and_replay(self, remote):
        state = self.start()
        remote.side_effect = [{"access_token": "vk-private-token", "state": state},
                              {"user": {"user_id": "42", "first_name": "Test", "last_name": "User"}}]
        query = {"code": "example", "state": state, "device_id": "device"}
        response = self.client.get("/auth/vk/callback", query_string=query)
        self.assertEqual(response.location, "/magic?lang=en")
        self.assertEqual(self.client.get("/api/session").json["user"],
                         {"id": "42", "name": "Test User", "provider": "vk"})
        self.assertEqual(remote.call_args_list[0].kwargs["data"]["device_id"], "device")
        with self.client.session_transaction() as session:
            self.assertNotIn("vk-private-token", str(dict(session)))
        self.assertEqual(self.client.get("/auth/vk/callback", query_string=query).status_code, 400)

    @patch("app.oauth_json")
    def test_missing_device_and_provider_mixup(self, remote):
        state = self.start()
        response = self.client.get("/auth/vk/callback", query_string={"state": state, "code": "x"})
        self.assertEqual(response.status_code, 400)
        state = self.start()
        response = self.client.get("/auth/yandex/callback", query_string={"state": state, "code": "x"})
        self.assertEqual(response.status_code, 400)
        remote.assert_not_called()

    @patch("app.oauth_json")
    def test_mismatched_token_state_is_rejected(self, remote):
        state = self.start()
        remote.return_value = {"access_token": "fake", "state": "wrong"}
        response = self.client.get("/auth/vk/callback", query_string={"state": state, "code": "x", "device_id": "d"})
        self.assertIn("auth_error=unavailable", response.location)
        self.assertEqual(remote.call_count, 1)
        self.assertIsNone(self.client.get("/api/session").json["user"])

    def test_unconfigured_vk_is_disabled(self):
        self.app.config["VK_CLIENT_ID"] = None
        self.assertFalse(self.client.get("/api/session").json["providers"]["vk"])
        self.assertEqual(self.client.get("/auth/vk").status_code, 503)
