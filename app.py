"""AI TRADING DESK PRO - Flask entry point. Run: python app.py (or double-click run.bat)."""
import threading
import webbrowser

from flask import Flask, jsonify

from config import Config
from database import db
from routes import dashboard, api_routes, ai_routes, journal_routes, settings_routes


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_db()
    for m in (dashboard, api_routes, ai_routes, journal_routes, settings_routes):
        app.register_blueprint(m.bp)

    @app.errorhandler(413)
    def too_big(_):
        return jsonify(error="File too large (max 4 MB)."), 413

    @app.errorhandler(500)
    def server_error(_):
        return jsonify(error="Internal server error. Check the terminal window for details."), 500

    @app.after_request
    def headers(r):
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["Cache-Control"] = "no-store" if r.mimetype == "application/json" else r.headers.get("Cache-Control", "no-cache")
        return r

    return app


app = create_app()

if __name__ == "__main__":
    url = f"http://127.0.0.1:{Config.PORT}"
    print(f"\n  AI TRADING DESK PRO running at {url}\n  Press CTRL+C to stop.\n")
    threading.Timer(1.2, lambda: webbrowser.open(url)).start()  # opens the browser automatically
    try:
        app.run(host="127.0.0.1", port=Config.PORT, debug=Config.DEBUG, use_reloader=False)
    except OSError as exc:
        raise SystemExit(f"\n  Cannot start on port {Config.PORT}: {exc}\n  Another program (or a second copy of this app) is using it. "
                         f"Close it, or put PORT=5001 in the .env file.\n")
