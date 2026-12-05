"""Flask server for the React portfolio. Build the frontend before starting."""

from pathlib import Path
import base64
import hashlib
import json
import os
import secrets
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
        VK_CLIENT_ID=os.getenv("VK_CLIENT_ID"),
        VK_REDIRECT_URI=os.getenv("VK_REDIRECT_URI"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(days=1),
    )
    if config:
        app.config.update(config)

    def provider_enabled(provider):
        prefix = provider.upper()
        keys = ["SECRET_KEY", f"{prefix}_CLIENT_ID", f"{prefix}_REDIRECT_URI"]
        if provider == "yandex":
            keys.append("YANDEX_CLIENT_SECRET")
        return all(app.config.get(k) for k in keys)

    @app.get("/auth/yandex", defaults={"provider": "yandex"})
    @app.get("/auth/vk", defaults={"provider": "vk"})
    def login(provider):
        if provider not in ("yandex", "vk"):
            abort(404)
        if not provider_enabled(provider):
            abort(503, "Login provider is not configured")
        prefix = provider.upper()
        state = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(48)
        session["oauth"] = {"provider": provider, "state": state, "verifier": verifier, "created": time.time(),
                            "lang": "en" if request.args.get("lang") == "en" else "ru"}
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        params = {
            "response_type": "code", "client_id": app.config[f"{prefix}_CLIENT_ID"],
            "redirect_uri": app.config[f"{prefix}_REDIRECT_URI"],
            "state": state, "code_challenge": challenge,
            "code_challenge_method": "S256" if provider == "yandex" else "s256",
        }
        if provider == "yandex":
            params["scope"] = "login:info"
        # VK ID supplies basic profile information without optional email/phone scopes.
        endpoint = "https://oauth.yandex.ru/authorize" if provider == "yandex" else "https://id.vk.ru/authorize"
        return redirect(endpoint + "?" + urlencode(params))

    @app.get("/auth/yandex/callback", defaults={"provider": "yandex"})
    @app.get("/auth/vk/callback", defaults={"provider": "vk"})
    def callback(provider):
        if provider not in ("yandex", "vk"):
            abort(404)
        pending = session.pop("oauth", None)
        if (not pending or pending.get("provider") != provider or time.time() - pending["created"] > 600
                or not secrets.compare_digest(request.args.get("state", "").encode(), pending["state"].encode())):
            abort(400, "Login expired or invalid. Please try again.")
        target = "/magic" + ("?lang=en" if pending["lang"] == "en" else "")
        if request.args.get("error"):
            return redirect(target + ("&" if "?" in target else "?") + "auth_error=cancelled")
        code = request.args.get("code")
        if not code:
            abort(400, "Missing authorization code")
        if provider == "vk" and not request.args.get("device_id"):
            abort(400, "Missing VK device identifier")
        try:
            if provider == "yandex":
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
            else:
                token = oauth_json("https://id.vk.ru/oauth2/auth", data={
                    "grant_type": "authorization_code", "code": code,
                    "client_id": app.config["VK_CLIENT_ID"],
                    "redirect_uri": app.config["VK_REDIRECT_URI"],
                    "device_id": request.args["device_id"],
                    "code_verifier": pending["verifier"], "state": pending["state"],
                })
                if not secrets.compare_digest(str(token["state"]).encode(), pending["state"].encode()):
                    raise ValueError("Invalid VK token response state")
                profile = oauth_json("https://id.vk.ru/oauth2/user_info", data={
                    "client_id": app.config["VK_CLIENT_ID"], "access_token": token["access_token"],
                })["user"]
                user = {"id": str(profile["user_id"]),
                        "name": " ".join(filter(None, [profile.get("first_name"), profile.get("last_name")])) or "VK user"}
            user["provider"] = provider
        except (URLError, ValueError, KeyError, TypeError):
            return redirect(target + ("&" if "?" in target else "?") + "auth_error=unavailable")
        session.clear()
        session.permanent = True
        session["user"] = user
        session["csrf"] = secrets.token_urlsafe(32)
        return redirect(target)

    @app.get("/api/session")
    def session_info():
        return jsonify(user=session.get("user"), csrf=session.get("csrf"),
                       providers={name: provider_enabled(name) for name in ("yandex", "vk")})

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
