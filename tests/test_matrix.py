import tempfile
import unittest
from pathlib import Path

from app import create_app


class MatrixTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.database = Path(self.directory.name) / "private" / "choices.sqlite3"
        self.config = {"TESTING": True, "SECRET_KEY": "test-only-key", "MAGIC_DATABASE": str(self.database)}
        self.app = create_app(config=self.config)
        self.client = self.app.test_client()

    def sign_in(self, client, user="alice"):
        with client.session_transaction() as session:
            session.clear()
            session["user"] = {"id": user, "name": "Test User"}
            session["csrf"] = "test-csrf"

    def choose(self, client, choice):
        return client.post("/api/magic/choice", json={"choice": choice}, headers={"X-CSRF-Token": "test-csrf"})

    def test_guest_cannot_read_or_save_choices(self):
        self.assertEqual(self.client.get("/api/magic").status_code, 401)
        self.assertEqual(self.choose(self.client, "red").status_code, 401)
        self.assertFalse(self.database.exists())

    def test_csrf_and_payload_validation(self):
        self.sign_in(self.client)
        self.assertEqual(self.client.post("/api/magic/choice", json={"choice": "red"}).status_code, 403)
        for choice in (None, "green", "RED", {"nested": "red"}, "red'); DROP TABLE magic_choices; --"):
            with self.subTest(choice=choice):
                self.assertEqual(self.choose(self.client, choice).status_code, 400)
        self.assertIsNone(self.client.get("/api/magic").json["previous_choice"])

    def test_choice_survives_logout_and_server_restart_and_is_private(self):
        self.sign_in(self.client)
        self.assertEqual(self.choose(self.client, "red").json, {"choice": "red"})
        self.assertEqual(self.client.get("/api/magic").json["previous_choice"], "red")
        self.client.post("/auth/logout", headers={"X-CSRF-Token": "test-csrf"})
        self.assertEqual(self.client.get("/api/magic").status_code, 401)
        restarted = create_app(config=self.config).test_client()
        self.sign_in(restarted, "bob")
        self.assertIsNone(restarted.get("/api/magic").json["previous_choice"])
        self.choose(restarted, "blue")
        self.sign_in(restarted, "alice")
        self.assertEqual(restarted.get("/api/magic").json["previous_choice"], "red")
        self.choose(restarted, "blue")
        self.assertEqual(restarted.get("/api/magic").json["previous_choice"], "blue")
        self.assertEqual(restarted.get("/api/magic").headers["Cache-Control"], "no-store")

    def test_database_is_not_served_as_a_public_file(self):
        self.sign_in(self.client)
        self.choose(self.client, "red")
        self.assertEqual(self.client.get("/instance/magic.sqlite3").status_code, 404)
