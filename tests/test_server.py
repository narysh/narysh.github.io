import tempfile
import unittest
from pathlib import Path

from app import create_app


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        build = Path(self.directory.name) / "dist"
        (build / "assets").mkdir(parents=True)
        (build / "index.html").write_text('<div id="root"></div>', encoding="utf-8")
        (build / "assets" / "app.js").write_text("console.log('ok')", encoding="utf-8")
        (build / "icon.svg").write_text("<svg/>", encoding="utf-8")
        (build.parent / "secret.txt").write_text("private", encoding="utf-8")
        self.client = create_app(build).test_client()

    def test_pages_support_direct_navigation(self):
        for path in ("/", "/?lang=en", "/magic", "/magic?lang=en"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn(b'id="root"', response.data)
                self.assertEqual(response.cache_control.max_age, 0)
                response.close()

    def test_build_assets(self):
        response = self.client.get("/assets/app.js")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"console.log", response.data)
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        response.close()
        with self.client.get("/icon.svg") as icon:
            self.assertEqual(icon.status_code, 200)

    def test_unknown_paths_and_private_files_are_not_served(self):
        for path in ("/missing", "/assets/missing.js", "/app.py", "/.git/config", "/.env",
                     "/assets/../../secret.txt", "/assets/%2e%2e/%2e%2e/secret.txt"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)


if __name__ == "__main__":
    unittest.main()
