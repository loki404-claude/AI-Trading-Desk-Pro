"""Market data / analysis JSON API."""
from flask import Blueprint, jsonify, request
from config import Config, SYMBOLS, SYMBOL_MAP, TIMEFRAMES, ai_providers
from database import db
from services import market_data as md, technical_analysis as ta, support_resistance as sr, risk_calculator as rc, news_service

bp = Blueprint("api", __name__, url_prefix="/api")


def _args():
    sym, tf = request.args.get("symbol", ""), request.args.get("tf", "1H")
    if sym not in SYMBOL_MAP:
        return None, None, (jsonify(error="Unknown symbol"), 400)
    if tf not in TIMEFRAMES:
        return None, None, (jsonify(error="Unknown timeframe"), 400)
    return sym, tf, None


@bp.get("/symbols")
def symbols():
    fav = {r["symbol"] for r in db.query("SELECT symbol FROM watchlist")}
    return jsonify([dict(s, favorite=s["symbol"] in fav) for s in SYMBOLS])


@bp.post("/favorites")
def favorites():
    sym = (request.get_json(silent=True) or {}).get("symbol")
    if sym not in SYMBOL_MAP:
        return jsonify(error="Unknown symbol"), 400
    if db.query("SELECT 1 FROM watchlist WHERE symbol=?", (sym,), one=True):
        db.execute("DELETE FROM watchlist WHERE symbol=?", (sym,))
        return jsonify(favorite=False)
    db.execute("INSERT INTO watchlist(symbol) VALUES(?)", (sym,))
    return jsonify(favorite=True)


@bp.get("/quotes")
def quotes():
    syms = [s for s in request.args.get("symbols", "").split(",") if s in SYMBOL_MAP] or [s["symbol"] for s in SYMBOLS]
    return jsonify(md.get_quotes(syms, refresh=request.args.get("refresh") == "1"))


@bp.get("/quote")
def quote():
    sym = request.args.get("symbol", "")
    if sym not in SYMBOL_MAP:
        return jsonify(error="Unknown symbol"), 400
    return jsonify(md.get_quote(sym))


@bp.get("/analysis")
def analysis():
    """Candles + indicators + support/resistance in a single response."""
    sym, tf, err = _args()
    if err:
        return err
    data = md.get_candles(sym, tf)
    candles = data["candles"]
    res = {"symbol": sym, "tf": tf, "candles": candles, "meta": data["meta"], "indicators": {"ok": False, "reason": data["meta"].get("note", "No data")},
           "sr": None}
    if candles:
        a = ta.analyze(candles)
        res["indicators"] = a
        daily = candles if tf == "1D" else md.get_candles(sym, "1D", 30)["candles"]
        res["sr"] = sr.compute(candles, tf, daily, (a.get("latest") or {}).get("atr") if a.get("ok") else None)
    return jsonify(res)


@bp.post("/risk")
def risk():
    try:
        maxr = float(db.get_settings().get("max_risk_pct", 2))
        return jsonify(rc.calculate(request.get_json(silent=True) or {}, maxr))
    except ValueError as e:
        return jsonify(error=str(e)), 400


@bp.get("/news")
def news():
    sym = request.args.get("symbol") or None
    return jsonify(news_service.get_news(sym if sym in SYMBOL_MAP else None))


@bp.get("/status")
def status():
    """Configuration status only - never returns the keys themselves."""
    provs = ai_providers()
    return jsonify(market={"provider": md.provider_name(), "configured": not md.using_demo(),
                           "requested": Config.MARKET_DATA_PROVIDER, "td_key": bool(Config.MARKET_DATA_API_KEY),
                           "td_used": md.td_usage(), "td_limit": Config.MARKET_DATA_DAILY},
                   ai={p: {"configured": bool(c["key"]), "models": c["models"]} for p, c in provs.items()},
                   mt5=md.mt5_status() if Config.MARKET_DATA_PROVIDER == "mt5" else None,
                   news={"provider": Config.NEWS_PROVIDER, "configured": bool(Config.NEWS_API_KEY)})
