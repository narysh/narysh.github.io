"""Local roulette prototype using the portfolio's existing Yandex login."""
import json
import secrets
import sqlite3
from pathlib import Path
from functools import wraps

from flask import abort, jsonify, request, send_from_directory, session

ROOT = Path(__file__).resolve().parent
import app as auth
RED = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
STIPEND = 2600
GOAL = 30_000_000
MAX_STAKE = 1_000_000_000_000
PAWN = [
    dict(id='house', title='Заложить дом', amount=4500),
    dict(id='kidney', title='Продать почку', amount=2200),
    dict(id='eye', title='Продать глаз', amount=1400),
    dict(id='lung', title='Продать часть лёгкого', amount=1800),
    dict(id='liver', title='Продать часть печени', amount=2000),
    dict(id='laptop', title='Продать ноутбук', amount=2500),
    dict(id='blood', title='Сдать кровь', amount=700),
]
CHARACTERS = [('npc-m', 'Мистер M', 1_000_000_000), ('npc-i', 'Мистер И', -100_000)]


def payout(number, kind, selected, stake):
    wins = {'red': number in RED, 'black': number != 0 and number not in RED,
            'even': number != 0 and number % 2 == 0, 'odd': number % 2 == 1,
            'number': number == selected}
    return stake * (36 if kind == 'number' else 2) if wins[kind] else 0


def create_app(config=None):
    app = auth.create_app(build_dir=ROOT / 'site' / 'dist', config=config)
    app.config.setdefault('CASINO_DATABASE', str(ROOT / 'instance' / 'casino.sqlite3'))
    app.config['MAGIC_DATABASE'] = str(ROOT / 'instance' / 'magic.sqlite3')

    def database():
        path = Path(app.config['CASINO_DATABASE'])
        path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute('CREATE TABLE IF NOT EXISTS wallets (user_id TEXT PRIMARY KEY, balance INTEGER NOT NULL CHECK(balance >= 0))')
        db.execute('CREATE TABLE IF NOT EXISTS spins (user_id TEXT NOT NULL, request_id TEXT NOT NULL, result TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(user_id, request_id))')
        db.execute('CREATE TABLE IF NOT EXISTS pledges (user_id TEXT NOT NULL, item TEXT NOT NULL, PRIMARY KEY(user_id,item))')
        db.execute('CREATE TABLE IF NOT EXISTS economy_versions (version INTEGER PRIMARY KEY)')
        db.execute('CREATE TABLE IF NOT EXISTS players (user_id TEXT PRIMARY KEY, name TEXT NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS ranking_characters (user_id TEXT PRIMARY KEY, name TEXT NOT NULL, balance INTEGER NOT NULL)')
        db.executemany('INSERT OR IGNORE INTO ranking_characters VALUES (?,?,?)', CHARACTERS)
        db.commit()
        db.execute('BEGIN IMMEDIATE')
        if db.execute('INSERT OR IGNORE INTO economy_versions VALUES (1)').rowcount:
            db.execute('UPDATE wallets SET balance = balance + 1600')
        user = session.get('user')
        if user:
            db.execute('INSERT INTO players VALUES (?,?) ON CONFLICT(user_id) DO UPDATE SET name=excluded.name', (user['id'], user['name']))
        db.commit()
        return db

    def protected(mutation=False):
        def decorate(function):
            @wraps(function)
            def wrapped(*args, **kwargs):
                if not session.get('user'):
                    return jsonify(error='authentication_required'), 401
                if mutation and not secrets.compare_digest(request.headers.get('X-CSRF-Token', '').encode(), session.get('csrf', '').encode()):
                    abort(403)
                if mutation and not session.get('csrf'):
                    abort(403)
                return function(*args, **kwargs)
            return wrapped
        return decorate

    def page():
        return send_from_directory(ROOT / 'casino' if request.path == '/magic' else ROOT / 'site' / 'dist', 'index.html', max_age=0)
    app.view_functions['page'] = page

    @app.get('/casino-assets/<path:filename>')
    def casino_asset(filename):
        return send_from_directory(ROOT / 'casino' / 'assets', filename, max_age=0)

    def standings(db):
        user = session['user']['id']
        participants = ('WITH participants AS (SELECT w.user_id,p.name,w.balance,0 AS character '
                        'FROM wallets w JOIN players p ON p.user_id=w.user_id UNION ALL '
                        'SELECT user_id,name,balance,1 AS character FROM ranking_characters) ')
        rows = db.execute(participants + 'SELECT *,RANK() OVER (ORDER BY balance DESC) AS place '
                          'FROM participants ORDER BY balance DESC,name COLLATE NOCASE,user_id LIMIT 20').fetchall()
        mine = db.execute('SELECT balance FROM wallets WHERE user_id=?', (user,)).fetchone()
        place = 1 + db.execute(participants + 'SELECT COUNT(*) FROM participants WHERE balance>?', (mine['balance'],)).fetchone()[0]
        total = db.execute(participants + 'SELECT COUNT(*) FROM participants').fetchone()[0]
        return dict(players=[dict(place=row['place'], name=row['name'], balance=row['balance'], me=not row['character'] and row['user_id']==user, character=bool(row['character'])) for row in rows],
                    mine=dict(place=place, name=session['user']['name'], balance=mine['balance'], me=True), total=total)

    @app.get('/api/casino/leaderboard')
    @protected()
    def leaderboard():
        db = database()
        try:
            with db:
                db.execute('INSERT OR IGNORE INTO wallets VALUES (?,?)', (session['user']['id'], STIPEND))
            return jsonify(standings(db))
        finally:
            db.close()

    @app.get('/api/casino')
    @protected()
    def state():
        user = session['user']
        db = database()
        try:
            with db:
                db.execute('INSERT OR IGNORE INTO wallets VALUES (?,?)', (user['id'], STIPEND))
            balance = db.execute('SELECT balance FROM wallets WHERE user_id=?', (user['id'],)).fetchone()['balance']
            history = db.execute('SELECT result FROM spins WHERE user_id=? ORDER BY rowid DESC LIMIT 12', (user['id'],)).fetchall()
            sold = {row['item'] for row in db.execute('SELECT item FROM pledges WHERE user_id=?', (user['id'],))}
            return jsonify(user=user, csrf=session['csrf'], balance=balance, goal=GOAL, stipend=STIPEND,
                           pawn=[dict(item, sold=item['id'] in sold) for item in PAWN], history=[json.loads(row['result']) for row in history],
                           leaderboard=standings(db))
        finally:
            db.close()

    @app.post('/api/casino/spin')
    @protected(mutation=True)
    def spin():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify(error='invalid_bet'), 400
        stake, kind, number, key = data.get('stake'), data.get('kind'), data.get('number'), data.get('request_id')
        if (type(stake) is not int or not 1 <= stake <= MAX_STAKE or kind not in ('red', 'black', 'even', 'odd', 'number')
                or not isinstance(key, str) or not 8 <= len(key) <= 80
                or (kind == 'number' and (type(number) is not int or not 0 <= number <= 36))):
            return jsonify(error='invalid_bet'), 400
        user = session['user']['id']
        db = database()
        try:
            db.execute('BEGIN IMMEDIATE')
            prior = db.execute('SELECT result FROM spins WHERE user_id=? AND request_id=?', (user, key)).fetchone()
            if prior:
                result = json.loads(prior['result'])
                if (result['stake'], result['kind'], result['selected']) != (stake, kind, number if kind == 'number' else None):
                    return jsonify(error='request_conflict'), 409
                return jsonify(result)
            db.execute('INSERT OR IGNORE INTO wallets VALUES (?,?)', (user, STIPEND))
            balance = db.execute('SELECT balance FROM wallets WHERE user_id=?', (user,)).fetchone()['balance']
            if balance < stake:
                return jsonify(error='insufficient_balance'), 409
            outcome = secrets.randbelow(37)
            credit = payout(outcome, kind, number, stake)
            result = dict(number=outcome, color='green' if outcome == 0 else 'red' if outcome in RED else 'black',
                          stake=stake, kind=kind, selected=number if kind == 'number' else None,
                          credit=credit, profit=credit-stake, balance=balance-stake+credit)
            db.execute('UPDATE wallets SET balance=? WHERE user_id=?', (result['balance'], user))
            db.execute('INSERT INTO spins(user_id,request_id,result) VALUES (?,?,?)', (user, key, json.dumps(result)))
            db.commit()
            return jsonify(result)
        finally:
            db.rollback()
            db.close()

    @app.post('/api/casino/reset')
    @protected(mutation=True)
    def reset():
        db = database()
        try:
            with db:
                db.execute('INSERT INTO wallets VALUES (?,?) ON CONFLICT(user_id) DO UPDATE SET balance=excluded.balance', (session['user']['id'], STIPEND))
                db.execute('DELETE FROM pledges WHERE user_id=?', (session['user']['id'],))
            return jsonify(balance=STIPEND)
        finally:
            db.close()

    @app.post('/api/casino/pawn')
    @protected(mutation=True)
    def pawn():
        data = request.get_json(silent=True)
        item = next((item for item in PAWN if isinstance(data, dict) and item['id'] == data.get('item')), None)
        if item is None:
            return jsonify(error='invalid_item'), 400
        db = database()
        user = session['user']['id']
        try:
            db.execute('BEGIN IMMEDIATE')
            db.execute('INSERT OR IGNORE INTO wallets VALUES (?,?)', (user, STIPEND))
            if not db.execute('INSERT OR IGNORE INTO pledges VALUES (?,?)', (user, item['id'])).rowcount:
                return jsonify(error='already_sold'), 409
            db.execute('UPDATE wallets SET balance=balance+? WHERE user_id=?', (item['amount'], user))
            balance = db.execute('SELECT balance FROM wallets WHERE user_id=?', (user,)).fetchone()['balance']
            db.commit()
            return jsonify(balance=balance, amount=item['amount'], title=item['title'])
        finally:
            db.rollback()
            db.close()
    @app.post('/api/casino/redeem')
    @protected(mutation=True)
    def redeem():
        data = request.get_json(silent=True)
        item = next((item for item in PAWN if isinstance(data, dict) and item['id'] == data.get('item')), None)
        if item is None:
            return jsonify(error='invalid_item'), 400
        db = database()
        user = session['user']['id']
        try:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('SELECT 1 FROM pledges WHERE user_id=? AND item=?', (user, item['id'])).fetchone():
                return jsonify(error='not_pledged'), 409
            wallet = db.execute('SELECT balance FROM wallets WHERE user_id=?', (user,)).fetchone()
            if wallet is None or wallet['balance'] < item['amount']:
                return jsonify(error='insufficient_balance'), 409
            db.execute('UPDATE wallets SET balance=balance-? WHERE user_id=?', (item['amount'], user))
            db.execute('DELETE FROM pledges WHERE user_id=? AND item=?', (user, item['id']))
            db.commit()
            return jsonify(balance=wallet['balance']-item['amount'], amount=item['amount'], title=item['title'])
        finally:
            db.rollback()
            db.close()
    return app
