import unittest
from casino import create_app


class CasinoServerTests(unittest.TestCase):
    def test_published_routes_and_assets(self):
        client = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'}).test_client()
        with client.get('/') as response:
            self.assertEqual(response.status_code, 200)
        with client.get('/magic') as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn('Magic — Roulette', response.text)
            self.assertIn('/casino-assets/casino.js', response.text)
        for path in ('/casino-assets/casino.js','/casino-assets/casino.css'):
            with client.get(path) as response:
                self.assertEqual(response.status_code, 200)
        self.assertEqual(client.get('/api/casino').status_code, 401)
        self.assertEqual(client.get('/api/casino/leaderboard').status_code, 401)
        for path in ('/casino.py','/.env','/instance/casino.sqlite3'):
            self.assertEqual(client.get(path).status_code, 404)
