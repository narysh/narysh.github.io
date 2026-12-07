import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from casino import create_app, payout, RED


class CasinoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app = create_app({'TESTING': True, 'SECRET_KEY': 'test-only', 'CASINO_DATABASE': str(Path(self.tmp.name) / 'casino.db')})
        self.client = self.app.test_client()

    def login(self, user='alice'):
        with self.client.session_transaction() as state:
            state['user'] = {'id': user, 'name': 'Test User'}
            state['csrf'] = 'csrf-test'

    def bet(self, **changes):
        payload = dict(stake=50, kind='red', number=None, request_id='request-0001')
        payload.update(changes)
        return self.client.post('/api/casino/spin', json=payload, headers={'X-CSRF-Token': 'csrf-test'})

    def test_guest_and_csrf(self):
        self.assertEqual(self.client.get('/api/casino').status_code, 401)
        self.assertEqual(self.bet().status_code, 401)
        self.login()
        self.assertEqual(self.client.post('/api/casino/spin', json={}).status_code, 403)
        self.assertEqual(self.client.post('/api/casino/reset').status_code, 403)

    def test_payouts_and_zero(self):
        for number in range(37):
            self.assertEqual(payout(number, 'number', number, 10), 360)
            self.assertEqual(payout(number, 'red', None, 10), 20 if number in RED else 0)
            self.assertEqual(payout(number, 'black', None, 10), 20 if number and number not in RED else 0)
            self.assertEqual(payout(number, 'even', None, 10), 20 if number and number % 2 == 0 else 0)
            self.assertEqual(payout(number, 'odd', None, 10), 20 if number % 2 else 0)

    @patch('casino.secrets.randbelow', return_value=1)
    def test_settlement_duplicate_and_conflict(self, random):
        self.login()
        result = self.bet().json
        self.assertEqual(result['balance'], 2650)
        self.assertEqual(self.bet().json, result)
        random.assert_called_once_with(37)
        self.assertEqual(self.bet(stake=100).status_code, 409)
        self.assertEqual(len(self.client.get('/api/casino').json['history']), 1)

    @patch('casino.secrets.randbelow', return_value=0)
    def test_validation_and_insufficient_funds(self, random):
        self.login()
        for values in ({'stake': 0}, {'stake': -1}, {'stake': True}, {'stake': 1.5}, {'kind': 'anything'}, {'kind': 'number', 'number': 37}):
            self.assertEqual(self.bet(**values).status_code, 400)
        self.assertEqual(self.bet(stake=1000).json['balance'], 1600)
        self.assertEqual(self.bet(stake=1000, request_id='request-0002').json['balance'], 600)
        self.assertEqual(self.bet(stake=1000, request_id='request-0003').status_code, 409)
        self.assertEqual(self.client.get('/api/casino').json['balance'], 600)

    @patch('casino.secrets.randbelow', return_value=0)
    def test_account_isolation_restart_and_reset(self, random):
        self.login()
        self.bet()
        self.login('bob')
        self.assertEqual(self.client.get('/api/casino').json['balance'], 2600)
        self.assertEqual(self.client.get('/api/casino').json['history'], [])
        self.login()
        self.assertEqual(self.client.get('/api/casino').json['balance'], 2550)
        response = self.client.post('/api/casino/reset', headers={'X-CSRF-Token': 'csrf-test'})
        self.assertEqual(response.json['balance'], 2600)
        self.assertEqual(len(self.client.get('/api/casino').json['history']), 1)


    def test_pawn_once_per_account_and_semester(self):
        def sell(item):
            return self.client.post('/api/casino/pawn', json={'item': item}, headers={'X-CSRF-Token': 'csrf-test'})
        self.assertEqual(sell('kidney').status_code, 401)
        self.login()
        self.assertEqual(self.client.post('/api/casino/pawn', json={'item': 'kidney'}).status_code, 403)
        self.assertEqual(sell('fake').status_code, 400)
        self.assertEqual(sell('kidney').json['balance'], 4800)
        self.assertEqual(sell('kidney').status_code, 409)
        self.assertEqual(self.client.get('/api/casino').json['balance'], 4800)
        self.assertTrue(next(i for i in self.client.get('/api/casino').json['pawn'] if i['id'] == 'kidney')['sold'])
        self.login('bob')
        self.assertEqual(sell('kidney').json['balance'], 4800)
        self.login()
        self.client.post('/api/casino/reset', headers={'X-CSRF-Token': 'csrf-test'})
        self.assertEqual(self.client.get('/api/casino').json['balance'], 2600)
        self.assertEqual(sell('kidney').json['balance'], 4800)

    def test_stipend_migration_is_only_applied_once(self):
        import sqlite3
        path = self.app.config['CASINO_DATABASE']
        db = sqlite3.connect(path)
        db.execute('CREATE TABLE wallets (user_id TEXT PRIMARY KEY, balance INTEGER NOT NULL)')
        db.execute("INSERT INTO wallets VALUES ('alice', 1060)")
        db.commit()
        db.close()
        self.login()
        self.assertEqual(self.client.get('/api/casino').json['balance'], 2660)
        self.assertEqual(self.client.get('/api/casino').json['balance'], 2660)

    @patch('casino.secrets.randbelow', return_value=0)
    def test_large_bet_and_all_in(self, random):
        self.login()
        self.client.post('/api/casino/pawn', json={'item': 'house'}, headers={'X-CSRF-Token': 'csrf-test'})
        self.assertEqual(self.client.get('/api/casino').json['balance'], 7100)
        self.assertEqual(self.bet(stake=5000).json['balance'], 2100)
        self.assertEqual(self.bet(stake=2101, request_id='large-0002').status_code, 409)
        result = self.bet(stake=2100, request_id='all-in-0003')
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json['balance'], 0)
        self.assertEqual(self.bet(stake=2100, request_id='all-in-0003').json, result.json)

    def test_updated_catalog_and_goal(self):
        self.login()
        state = self.client.get('/api/casino').json
        self.assertEqual(state['goal'], 30_000_000)
        self.assertEqual({i['id'] for i in state['pawn']}, {'house', 'kidney', 'eye', 'lung', 'liver', 'laptop', 'blood'})

    def test_leaderboard_auth_ties_balance_updates_and_privacy(self):
        self.assertEqual(self.client.get('/api/casino/leaderboard').status_code,401)
        self.login('alice')
        self.client.get('/api/casino')
        self.login('bob')
        data=self.client.get('/api/casino/leaderboard').json
        self.assertEqual(data['total'],4)
        self.assertEqual([p['place'] for p in data['players']],[1,2,2,4])
        self.assertEqual(sum(p['me'] for p in data['players']),1)
        self.assertEqual(set(data['players'][0]),{'place','name','balance','me','character'})
        self.client.post('/api/casino/pawn',json={'item':'house'},headers={'X-CSRF-Token':'csrf-test'})
        data=self.client.get('/api/casino/leaderboard').json
        self.assertTrue(data['players'][1]['me'])
        self.assertEqual(data['players'][1]['balance'],7100)
        self.login('alice')
        self.assertEqual(self.client.get('/api/casino/leaderboard').json['mine']['place'],3)
        with self.client.session_transaction() as state:
            state['user']['name']='Updated name'
            state.modified=True
        data=self.client.get('/api/casino/leaderboard').json
        self.assertEqual(data['mine']['name'],'Updated name')

    def test_fictional_characters_have_separate_signed_balances(self):
        self.login()
        data=self.client.get('/api/casino/leaderboard').json
        characters={p['name']:p['balance'] for p in data['players'] if p['character']}
        self.assertEqual(characters,{'Мистер M':1_000_000_000,'Мистер И':-100_000})
        self.assertEqual(data['mine']['balance'],2600)
        self.assertEqual(data['mine']['place'],2)
        self.assertFalse(any(p['me'] for p in data['players'] if p['character']))

    def test_leaderboard_keeps_own_rank_outside_top_twenty(self):
        import sqlite3
        self.login()
        self.client.get('/api/casino')
        db=sqlite3.connect(self.app.config['CASINO_DATABASE'])
        for i in range(25):
            db.execute('INSERT INTO wallets VALUES (?,?)',(f'other-{i}',10000+i))
            db.execute('INSERT INTO players VALUES (?,?)',(f'other-{i}',f'Player {i}'))
        db.commit()
        db.close()
        data=self.client.get('/api/casino/leaderboard').json
        self.assertEqual(len(data['players']),20)
        self.assertEqual(data['total'],28)
        self.assertEqual(data['mine']['place'],27)
        self.assertFalse(any(p['me'] for p in data['players']))
        self.assertEqual(data['players'][1]['balance'],10024)

    def test_redeem_does_not_duplicate_charges_and_allows_pledging_again(self):
        def action(route, item='house', csrf=True):
            return self.client.post('/api/casino/'+route, json={'item':item}, headers={'X-CSRF-Token':'csrf-test'} if csrf else {})
        self.assertEqual(action('redeem').status_code, 401)
        self.login()
        self.assertEqual(action('redeem', csrf=False).status_code, 403)
        self.assertEqual(action('redeem', item='fake').status_code, 400)
        self.assertEqual(action('redeem').status_code, 409)
        self.assertEqual(action('pawn').json['balance'], 7100)
        self.login('bob')
        self.assertEqual(action('redeem').status_code, 409)
        self.login()
        self.assertEqual(action('redeem').json['balance'], 2600)
        self.assertEqual(action('redeem').status_code, 409)
        self.assertEqual(self.client.get('/api/casino').json['balance'], 2600)
        self.assertEqual(action('pawn').json['balance'], 7100)

    @patch('casino.secrets.randbelow', return_value=0)
    def test_redeem_without_funds_keeps_item_pledged(self, random):
        self.login()
        self.client.post('/api/casino/pawn', json={'item':'house'}, headers={'X-CSRF-Token':'csrf-test'})
        self.bet(stake=5000)
        response=self.client.post('/api/casino/redeem', json={'item':'house'}, headers={'X-CSRF-Token':'csrf-test'})
        self.assertEqual(response.status_code,409)
        data=self.client.get('/api/casino').json
        self.assertEqual(data['balance'],2100)
        self.assertTrue(next(i for i in data['pawn'] if i['id']=='house')['sold'])

if __name__ == '__main__':
    unittest.main()
