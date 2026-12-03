"""AI layer: any OpenAI-compatible API (Gemini, Groq, custom). Keys stay on the server."""
import json
import time
from datetime import datetime, timezone

import requests

from config import ai_providers, SYMBOL_MAP
from services import market_data, technical_analysis as ta, support_resistance as sr

SYSTEM = """You are the AI Market Analyst inside "AI TRADING DESK PRO", an educational market-analysis tool.
STRICT RULES:
- Use ONLY the JSON market context supplied. NEVER invent prices, indicator values, news, events or levels.
- If data_status is "simulated", begin with a clear warning that the data is simulated demo data, not real market data.
- If data is "unavailable", "cached" or "delayed", say so and state the data timestamp. If the context lacks something (e.g. DXY, news), say it is not provided.
- Never promise profit or certainty, never give guaranteed entries/predictions, never say a level will definitely hold or break.
- You are educational only: you do not execute trades and this is not financial advice.
- Present possible scenarios with invalidation conditions. Mention risk warnings and limitations of confidence.
- Reply in the user's language (English, Hindi, or Hinglish). Use clear Markdown."""

ANALYSIS_PROMPT = """Write a structured analysis of {symbol} on the {tf} timeframe using the context.
Sections: 1) Data status & timestamp 2) Market structure & trend 3) Bias (bullish/bearish/neutral) 4) Support zones 5) Resistance zones
6) RSI, EMA, MACD interpretation 7) ATR & volatility context 8) Possible scenarios (bullish / bearish) with invalidation conditions
9) Relevant market session 10) Risk warnings 11) Confidence (Low/Medium/High) with limitations.
Language: {lang}."""


MAX_TOKENS = 4096  # "thinking" models spend part of this budget on reasoning, so keep it generous


def _api_reason(r):
    """Short, human reason for a failed AI request."""
    known = {401: "invalid API key", 403: "access denied", 404: "model not found", 429: "rate limit / quota reached"}
    if r.status_code in known:
        return known[r.status_code]
    try:
        err = r.json()
        err = err[0] if isinstance(err, list) and err else err
        msg = (err.get("error") or {}).get("message") if isinstance(err, dict) else None
    except ValueError:
        msg = None
    return f"HTTP {r.status_code}" + (f" ({str(msg)[:120]})" if msg else "")


def list_models():
    out = []
    for prov, cfg in ai_providers().items():
        for m in cfg["models"]:
            out.append({"id": f"{prov}::{m}", "provider": prov, "model": m, "label": f"{prov.capitalize()} - {m}",
                        "configured": bool(cfg["key"])})
    return out


def _r(v, d=4):
    return None if v is None else round(v, d)


def build_context(symbol, tf):
    """Collect real data into a compact dict. Returns (context, error_message)."""
    data = market_data.get_candles(symbol, tf)
    meta, candles = data["meta"], data["candles"]
    if not candles:
        return None, f"No market data available for {symbol} {tf}: {meta.get('note', 'unknown error')}"
    a = ta.analyze(candles)
    daily = market_data.get_candles(symbol, "1D", 30)["candles"] if tf != "1D" else candles
    levels = sr.compute(candles, tf, daily, (a.get("latest") or {}).get("atr"))
    last = candles[-1]
    ts = datetime.fromtimestamp(last["time"], timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    ctx = {"symbol": symbol, "name": SYMBOL_MAP[symbol]["name"], "category": SYMBOL_MAP[symbol]["category"], "timeframe": tf,
           "data_provider": meta["provider"], "data_status": meta["status"], "data_note": meta.get("note", ""),
           "last_candle_time": ts, "now_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
           "last_price": last["close"], "last_10_candles_ohlc": [[c["open"], c["high"], c["low"], c["close"]] for c in candles[-10:]]}
    if a.get("ok"):
        ctx["indicators"] = {k: _r(v) for k, v in a["latest"].items()}
        ctx["indicator_states"], ctx["summary"] = a["states"], a["summary"]
    else:
        ctx["indicators"] = a["reason"]
    ctx["support_resistance_zones"] = [{"type": z["type"], "low": _r(z["low"]), "high": _r(z["high"]), "touches": z["touches"]}
                                       for z in levels["zones"]]
    ctx["key_levels"] = [{"name": k["name"], "price": _r(k["price"])} for k in levels["key_levels"]]
    return ctx, None


def chat(messages, model_id=None, fallback=True):
    """Send messages; returns {"text","model"} or {"error"}. Tries other configured models on failure."""
    provs = ai_providers()
    models = [m for m in list_models() if provs[m["provider"]]["key"]]
    if not models:
        return {"error": "No AI key configured. Add GEMINI_API_KEY or GROQ_API_KEY in the .env file and restart."}
    order = [m for m in models if m["id"] == model_id] + [m for m in models if m["id"] != model_id] if fallback else \
        [m for m in models if m["id"] == model_id] or models[:1]
    errors = []
    for m in order:
        cfg = provs[m["provider"]]
        try:
            body = {"model": m["model"], "messages": messages, "temperature": 0.3, "max_tokens": MAX_TOKENS}
            if m["provider"] == "groq" and "gpt-oss" in m["model"]:
                body["reasoning_effort"] = "low"  # gpt-oss reasons before answering: keep it quick and cheap
            r = requests.post(f"{cfg['base_url']}/chat/completions", timeout=90,
                              headers={"Authorization": f"Bearer {cfg['key']}", "Content-Type": "application/json"}, json=body)
            if r.status_code == 200:
                choice = r.json()["choices"][0]
                text = (choice["message"].get("content") or "").strip()
                if text:
                    if choice.get("finish_reason") == "length":
                        text += "\n\n*(The reply was cut off because it reached the length limit.)*"
                    return {"text": text, "model": m["label"]}
                errors.append(f"{m['label']}: empty reply")
            else:
                errors.append(f"{m['label']}: {_api_reason(r)}")
        except (requests.RequestException, KeyError, ValueError, IndexError):
            errors.append(f"{m['label']}: network or response error")
    return {"error": "AI request failed. " + " | ".join(errors)}


def analyze(symbol, tf, model_id, lang):
    ctx, err = build_context(symbol, tf)
    if err:
        return {"error": err}
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": "MARKET CONTEXT (JSON):\n" + json.dumps(ctx) + "\n\n" +
             ANALYSIS_PROMPT.format(symbol=symbol, tf=tf, lang=lang)}]
    res = chat(msgs, model_id)
    res["context"] = ctx
    return res


def chat_with_context(user_text, history, symbol, tf, model_id):
    ctx, err = build_context(symbol, tf)
    ctx_txt = json.dumps(ctx) if ctx else f"No market data available right now ({err})."
    # one single system message: the most compatible shape across Gemini / Groq / custom providers
    msgs = [{"role": "system", "content": SYSTEM + "\nAnswer concept questions normally. For questions about live data use only this context."
             "\n\nSELECTED ASSET CONTEXT (JSON):\n" + ctx_txt}]
    msgs += history[-12:] + [{"role": "user", "content": user_text}]
    return chat(msgs, model_id)
