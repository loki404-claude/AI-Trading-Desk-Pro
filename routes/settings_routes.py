from flask import Blueprint, jsonify, request
from config import SYMBOL_MAP, TIMEFRAMES
from database import db

bp = Blueprint("settings_api", __name__, url_prefix="/api/settings")


@bp.get("")
def get():
    return jsonify(db.get_settings())


@bp.post("")
def save():
    d = request.get_json(silent=True) or {}
    try:
        checks = {"default_symbol": lambda v: v in SYMBOL_MAP, "default_tf": lambda v: v in TIMEFRAMES,
                  "theme": lambda v: v in ("dark", "graphite"), "favorites_only": lambda v: v in ("0", "1"),
                  "refresh_seconds": lambda v: 10 <= int(v) <= 600, "max_risk_pct": lambda v: 0 < float(v) <= 100}
        for k, ok in checks.items():
            if k in d:
                if not ok(str(d[k])):
                    return jsonify(error=f"Invalid value for {k}"), 400
                db.set_setting(k, d[k])
    except ValueError:
        return jsonify(error="Invalid number"), 400
    return jsonify(db.get_settings())
