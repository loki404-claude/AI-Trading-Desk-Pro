"""Page routes (HTML)."""
from flask import Blueprint, render_template, send_from_directory, abort
from config import Config, SYMBOLS, CONTRACT_DEFAULTS, TIMEFRAMES
from database import db

bp = Blueprint("pages", __name__)

PAGES = [("dashboard", "/", "Dashboard"), ("charts", "/charts", "Charts"), ("analysis", "/analysis", "Market Analysis"),
         ("ai_analyst", "/ai-analyst", "AI Analyst"), ("ai_chat", "/ai-chat", "AI Chat"),
         ("risk", "/risk", "Risk Calculator"), ("journal", "/journal", "Trading Journal"),
         ("news", "/news", "Market News"), ("settings", "/settings", "Settings")]


def page(name, template):
    s = db.get_settings()
    return render_template(template, pages=PAGES, active=name, settings=s, symbols=SYMBOLS, timeframes=TIMEFRAMES,
                           contracts=CONTRACT_DEFAULTS)


@bp.route("/")
def dashboard(): return page("dashboard", "dashboard.html")
@bp.route("/charts")
def charts(): return page("charts", "charts.html")
@bp.route("/analysis")
def analysis(): return page("analysis", "analysis.html")
@bp.route("/ai-analyst")
def ai_analyst(): return page("ai_analyst", "ai_analyst.html")
@bp.route("/ai-chat")
def ai_chat(): return page("ai_chat", "ai_chat.html")
@bp.route("/risk")
def risk(): return page("risk", "risk_calculator.html")
@bp.route("/journal")
def journal(): return page("journal", "journal.html")
@bp.route("/news")
def news(): return page("news", "news.html")
@bp.route("/settings")
def settings(): return page("settings", "settings.html")


@bp.route("/uploads/<name>")
def uploads(name):
    if "/" in name or "\\" in name or ".." in name:
        abort(404)
    return send_from_directory(Config.UPLOAD_DIR, name)
