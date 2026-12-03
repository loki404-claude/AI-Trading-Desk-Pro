"""Trading journal CRUD + stats. Journal data is user-entered, never market data."""
import math
import secrets
from datetime import datetime
from flask import Blueprint, jsonify, request
from config import Config, SYMBOL_MAP, TIMEFRAMES
from database import db

bp = Blueprint("journal", __name__, url_prefix="/api/journal")
MAGIC = {b"\x89PNG\r\n\x1a\n": "png", b"\xff\xd8\xff": "jpg", b"RIFF": "webp"}


def _f(v):
    if v in (None, ""):
        return None
    f = float(v)
    if not math.isfinite(f):
        raise ValueError
    return f


def r_multiple(t):
    """Realized R = profit / planned risk (needs entry, exit, stop)."""
    if t["exit_price"] is None or t["stop_loss"] is None or t["entry"] == t["stop_loss"]:
        return None
    sign = 1 if t["direction"] == "long" else -1
    return sign * (t["exit_price"] - t["entry"]) / abs(t["entry"] - t["stop_loss"])


def planned_rr(t):
    if t["take_profit"] is None or t["stop_loss"] is None or t["entry"] == t["stop_loss"]:
        return None
    return abs(t["take_profit"] - t["entry"]) / abs(t["entry"] - t["stop_loss"])


def _save_upload(file):
    data = file.read(Config.MAX_CONTENT_LENGTH + 1)
    if not data or len(data) > 3 * 1024 * 1024:
        raise ValueError("Screenshot must be under 3 MB.")
    ext = next((e for m, e in MAGIC.items() if data.startswith(m)), None)
    if ext == "webp" and data[8:12] != b"WEBP":
        ext = None
    if not ext:
        raise ValueError("Only PNG, JPG or WEBP images are allowed.")
    name = f"{secrets.token_hex(12)}.{ext}"
    (Config.UPLOAD_DIR / name).write_bytes(data)
    return name


@bp.get("")
def list_trades():
    where, args = [], []
    for col, key in (("asset", "asset"), ("result", "result"), ("setup", "setup")):
        if request.args.get(key):
            where.append(f"{col}=?")
            args.append(request.args[key])
    if request.args.get("month"):
        where.append("substr(trade_date,1,7)=?")
        args.append(request.args["month"])
    rows = db.query("SELECT * FROM journal" + (" WHERE " + " AND ".join(where) if where else "") +
                    " ORDER BY trade_date DESC, id DESC", args)
    for t in rows:
        t["r"], t["planned_rr"] = r_multiple(t), planned_rr(t)
    return jsonify(rows)


@bp.post("")
def add_trade():
    form = request.form
    try:
        asset, direction, result = form.get("asset", ""), form.get("direction", ""), form.get("result", "open")
        if asset not in SYMBOL_MAP or direction not in ("long", "short") or result not in ("win", "loss", "breakeven", "open"):
            raise ValueError("Invalid asset, direction or result.")
        entry = _f(form.get("entry"))
        if entry is None or entry <= 0:
            raise ValueError("Entry price is required.")
        datetime.strptime(form.get("trade_date", ""), "%Y-%m-%d")
        tf = form.get("timeframe") if form.get("timeframe") in TIMEFRAMES else None
        shot = _save_upload(request.files["screenshot"]) if request.files.get("screenshot") and request.files["screenshot"].filename else None
        db.execute("""INSERT INTO journal(asset,direction,entry,exit_price,stop_loss,take_profit,trade_date,timeframe,setup,risk_pct,result,notes,screenshot)
                      VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                   (asset, direction, entry, _f(form.get("exit_price")), _f(form.get("stop_loss")), _f(form.get("take_profit")),
                    form["trade_date"], tf, form.get("setup", "")[:80], _f(form.get("risk_pct")), result, form.get("notes", "")[:2000], shot))
        return jsonify(ok=True)
    except (ValueError, TypeError) as e:
        return jsonify(error=str(e) or "Please check the numbers and date you entered."), 400


@bp.delete("/<int:tid>")
def delete_trade(tid):
    row = db.query("SELECT screenshot FROM journal WHERE id=?", (tid,), one=True)
    if row and row["screenshot"]:
        (Config.UPLOAD_DIR / row["screenshot"]).unlink(missing_ok=True)
    db.execute("DELETE FROM journal WHERE id=?", (tid,))
    return jsonify(ok=True)


@bp.get("/stats")
def stats():
    rows = db.query("SELECT * FROM journal WHERE result!='open' ORDER BY trade_date, id")
    wins = sum(t["result"] == "win" for t in rows)
    losses = sum(t["result"] == "loss" for t in rows)
    cum, curve, by_month, by_setup = 0.0, [], {}, {}
    for t in rows:
        r = r_multiple(t)
        cum += r or 0
        curve.append({"date": t["trade_date"], "cum_r": round(cum, 2)})
        for bucket, key in ((by_month, t["trade_date"][:7]), (by_setup, t["setup"] or "(none)")):
            b = bucket.setdefault(key, {"trades": 0, "wins": 0, "r": 0.0})
            b["trades"] += 1
            b["wins"] += t["result"] == "win"
            b["r"] += r or 0
    rr = [planned_rr(t) for t in rows if planned_rr(t) is not None]
    fmt = lambda d: [dict(k=k, trades=v["trades"], win_rate=round(v["wins"] / v["trades"] * 100, 1), total_r=round(v["r"], 2))
                     for k, v in sorted(d.items())]
    return jsonify(closed=len(rows), wins=wins, losses=losses, win_rate=round(wins / len(rows) * 100, 1) if rows else None,
                   total_r=round(cum, 2), avg_planned_rr=round(sum(rr) / len(rr), 2) if rr else None,
                   curve=curve, by_month=fmt(by_month), by_setup=fmt(by_setup))
