"""Flask server for the React portfolio. Build the frontend before starting."""

from pathlib import Path

from flask import Flask, send_from_directory


def create_app(build_dir=None):
    build = Path(build_dir) if build_dir else Path(__file__).parent / "site" / "dist"
    app = Flask(__name__, static_folder=None)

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
        from flask import request

        return send_from_directory(build, request.path.lstrip("/"))

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    return app
