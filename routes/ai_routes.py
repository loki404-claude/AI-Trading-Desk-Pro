"""AI analyst + chat endpoints."""
from flask import Blueprint, jsonify, request
from config import SYMBOL_MAP, TIMEFRAMES
from database import db
from services import ai_service

bp = Blueprint("ai", __name__, url_prefix="/api/ai")


@bp.get("/models")
def models():
    return jsonify(ai_service.list_models())


@bp.post("/analyze")
def analyze():
    d = request.get_json(silent=True) or {}
    if d.get("symbol") not in SYMBOL_MAP or d.get("tf") not in TIMEFRAMES:
        return jsonify(error="Invalid symbol or timeframe"), 400
    lang = d.get("lang") if d.get("lang") in ("English", "Hindi", "Hinglish") else "English"
    res = ai_service.analyze(d["symbol"], d["tf"], d.get("model"), lang)
    return jsonify(res), (502 if "error" in res else 200)


@bp.post("/chat")
def chat():
    d = request.get_json(silent=True) or {}
    text = (d.get("message") or "").strip()
    if not text or len(text) > 4000:
        return jsonify(error="Message must be 1-4000 characters."), 400
    if d.get("symbol") not in SYMBOL_MAP or d.get("tf") not in TIMEFRAMES:
        return jsonify(error="Invalid symbol or timeframe"), 400
    hist = db.query("SELECT role, content FROM (SELECT * FROM chat_history ORDER BY id DESC LIMIT 12) ORDER BY id")
    res = ai_service.chat_with_context(text, hist, d["symbol"], d["tf"], d.get("model"))
    if "error" in res:
        return jsonify(res), 502
    db.execute("INSERT INTO chat_history(role,content) VALUES('user',?)", (text,))
    db.execute("INSERT INTO chat_history(role,content) VALUES('assistant',?)", (res["text"],))
    return jsonify(res)


@bp.get("/history")
def history():
    return jsonify(db.query("SELECT role, content FROM chat_history ORDER BY id DESC LIMIT 60")[::-1])


@bp.delete("/history")
def clear():
    db.execute("DELETE FROM chat_history")
    return jsonify(ok=True)
