"""Flask server for the React portfolio. Build the frontend before starting."""

from pathlib import Path
import base64
import hashlib
import json
import os
import secrets
import sqlite3
import time
from datetime import timedelta
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import URLError

from dotenv import load_dotenv
from flask import Flask, abort, jsonify, redirect, request, send_from_directory, session


def oauth_json(url, *, data=None, headers=None):
    req = Request(url, data=urlencode(data).encode() if data else None, headers=headers or {})
    with urlopen(req, timeout=15) as response:
        return json.load(response)


def create_app(build_dir=None, config=None):
    load_dotenv(Path(__file__).parent / ".env")
    build = Path(build_dir) if build_dir else Path(__file__).parent / "site" / "dist"
    app = Flask(__name__, static_folder=None)
    app.config.update(
        SECRET_KEY=os.getenv("FLASK_SECRET_KEY"),
        YANDEX_CLIENT_ID=os.getenv("YANDEX_CLIENT_ID"),
        YANDEX_CLIENT_SECRET=os.getenv("YANDEX_CLIENT_SECRET"),
        YANDEX_REDIRECT_URI=os.getenv("YANDEX_REDIRECT_URI"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(days=1),
        MAGIC_DATABASE=str(Path(app.instance_path) / "magic.sqlite3"),
    )
    if config:
        app.config.update(config)

    @app.get("/auth/yandex")
    def login():
        if not all(app.config.get(k) for k in (
            "SECRET_KEY", "YANDEX_CLIENT_ID", "YANDEX_CLIENT_SECRET", "YANDEX_REDIRECT_URI"
        )):
            abort(503, "Yandex login is not configured")
        state = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(48)
        session["oauth"] = {"state": state, "verifier": verifier, "created": time.time(),
                            "lang": "en" if request.args.get("lang") == "en" else "ru"}
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        return redirect("https://oauth.yandex.ru/authorize?" + urlencode({
            "response_type": "code", "client_id": app.config["YANDEX_CLIENT_ID"],
            "redirect_uri": app.config["YANDEX_REDIRECT_URI"], "scope": "login:info",
            "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
        }))

    @app.get("/auth/yandex/callback")
    def callback():
        pending = session.pop("oauth", None)
        if (not pending or time.time() - pending["created"] > 600
                or not secrets.compare_digest(request.args.get("state", "").encode(), pending["state"].encode())):
            abort(400, "Login expired or invalid. Please try again.")
        target = "/magic" + ("?lang=en" if pending["lang"] == "en" else "")
        if request.args.get("error"):
            return redirect(target + ("&" if "?" in target else "?") + "auth_error=cancelled")
        code = request.args.get("code")
        if not code:
            abort(400, "Missing authorization code")
        try:
            token = oauth_json("https://oauth.yandex.ru/token", data={
                "grant_type": "authorization_code", "code": code,
                "client_id": app.config["YANDEX_CLIENT_ID"],
                "client_secret": app.config["YANDEX_CLIENT_SECRET"],
                "code_verifier": pending["verifier"],
            })
            profile = oauth_json("https://login.yandex.ru/info?format=json", headers={
                "Authorization": "OAuth " + token["access_token"],
            })
            user = {"id": str(profile["id"]),
                    "name": profile.get("display_name") or profile.get("real_name") or profile["login"]}
        except (URLError, ValueError, KeyError, TypeError):
            return redirect(target + ("&" if "?" in target else "?") + "auth_error=unavailable")
        session.clear()
        session.permanent = True
        session["user"] = user
        session["csrf"] = secrets.token_urlsafe(32)
        return redirect(target)

    @app.get("/api/session")
    def session_info():
        return jsonify(user=session.get("user"), csrf=session.get("csrf"))

    def magic_database():
        path = Path(app.config["MAGIC_DATABASE"])
        path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(path, timeout=5)
        db.execute("CREATE TABLE IF NOT EXISTS magic_choices ("
                   "user_id TEXT PRIMARY KEY, choice TEXT NOT NULL CHECK(choice IN ('red', 'blue')), "
                   "chosen_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
        return db

    @app.get("/api/magic")
    def magic_state():
        if not session.get("user"):
            return jsonify(error="authentication_required"), 401
        db = magic_database()
        try:
            row = db.execute("SELECT choice FROM magic_choices WHERE user_id = ?",
                             (session["user"]["id"],)).fetchone()
        finally:
            db.close()
        return jsonify(user=session["user"], csrf=session.get("csrf"), previous_choice=row[0] if row else None)

    @app.post("/api/magic/choice")
    def magic_choice():
        if not session.get("user"):
            return jsonify(error="authentication_required"), 401
        csrf = session.get("csrf")
        if not csrf or not secrets.compare_digest(request.headers.get("X-CSRF-Token", "").encode(), csrf.encode()):
            abort(403)
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or data.get("choice") not in ("red", "blue"):
            return jsonify(error="invalid_choice"), 400
        db = magic_database()
        try:
            with db:
                db.execute("INSERT INTO magic_choices(user_id, choice) VALUES (?, ?) "
                           "ON CONFLICT(user_id) DO UPDATE SET choice = excluded.choice, chosen_at = CURRENT_TIMESTAMP",
                           (session["user"]["id"], data["choice"]))
        finally:
            db.close()
        return jsonify(choice=data["choice"])

    @app.post("/auth/logout")
    def logout():
        csrf = session.get("csrf")
        if not csrf or not secrets.compare_digest(request.headers.get("X-CSRF-Token", "").encode(), csrf.encode()):
            abort(403)
        session.clear()
        return "", 204

    @app.get("/")
    @app.get("/magic")
    def page():
        return send_from_directory(build, "index.html", max_age=0)

    @app.get("/assets/<path:filename>")
    def asset(filename):
        return send_from_directory(build / "assets", filename, max_age=31536000)

    @app.get("/icon.svg")
    @app.get("/robots.txt")
    @app.get("/sitemap.xml")
    def public_file():
        return send_from_directory(build, request.path.lstrip("/"))

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.path.startswith(("/auth/", "/api/")):
            response.headers["Cache-Control"] = "no-store"
            response.headers["Referrer-Policy"] = "no-referrer"
        return response

    return app
