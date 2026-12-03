"""News via Finnhub or NewsAPI. Nothing is invented: no key -> clear message."""
import time
import requests
from config import Config, SYMBOL_MAP

KEYWORDS = {"Metals": ["gold", "xau", "silver", "xag", "bullion", "precious metal"],
            "Crypto": ["bitcoin", "btc", "ethereum", "eth", "solana", "crypto"],
            "Indices": ["stocks", "wall street", "s&p", "nasdaq", "dow", "dax", "ftse", "equities"]}
CUR = {"EUR": "euro", "USD": "dollar", "GBP": "pound", "JPY": "yen", "CHF": "franc", "AUD": "aussie", "NZD": "kiwi", "CAD": "loonie"}
_cache = {}


def _keywords(symbol):
    info = SYMBOL_MAP.get(symbol)
    if not info:
        return []
    if info["category"] == "Forex":
        return [c.lower() for c in symbol.split("/")] + [CUR[c] for c in symbol.split("/") if c in CUR]
    kws = KEYWORDS.get(info["category"], [])
    if info["category"] != "Indices" and info["name"].lower() not in kws:
        kws = kws + [info["name"].lower()]
    return kws


def get_news(symbol=None):
    if not Config.NEWS_API_KEY:
        return {"configured": False, "items": [], "message": "News is not configured. Add NEWS_API_KEY (Finnhub or NewsAPI) in .env and restart."}
    key = (Config.NEWS_PROVIDER, symbol or "")
    if key in _cache and time.time() - _cache[key][0] < 300:
        return _cache[key][1]
    cat = SYMBOL_MAP.get(symbol, {}).get("category", "") if symbol else ""
    try:
        if Config.NEWS_PROVIDER == "newsapi":
            kws = _keywords(symbol) or ["forex", "gold", "bitcoin"]
            r = requests.get("https://newsapi.org/v2/everything", timeout=12, params={
                "q": " OR ".join(f'"{k}"' for k in kws[:4]), "language": "en", "sortBy": "publishedAt", "pageSize": 30,
                "apiKey": Config.NEWS_API_KEY})
            j = r.json()
            if r.status_code != 200:
                raise ValueError(j.get("message", f"HTTP {r.status_code}"))
            from datetime import datetime
            items = [{"headline": a["title"], "source": (a.get("source") or {}).get("name", ""), "url": a["url"],
                      "time": int(datetime.fromisoformat(a["publishedAt"].replace("Z", "+00:00")).timestamp()),
                      "summary": a.get("description") or ""} for a in j.get("articles", []) if a.get("title")]
        else:
            fc = {"Forex": "forex", "Crypto": "crypto"}.get(cat, "general")
            r = requests.get("https://finnhub.io/api/v1/news", params={"category": fc, "token": Config.NEWS_API_KEY}, timeout=12)
            if r.status_code != 200:
                raise ValueError(f"HTTP {r.status_code} (check NEWS_API_KEY)")
            items = [{"headline": a.get("headline", ""), "source": a.get("source", ""), "url": a.get("url", ""),
                      "time": a.get("datetime", 0), "summary": a.get("summary", "")} for a in r.json()]
            kws = _keywords(symbol) if cat in ("Metals", "Indices") else []
            if kws:
                items = [i for i in items if any(k in (i["headline"] + " " + i["summary"]).lower() for k in kws)]
        res = {"configured": True, "items": sorted(items, key=lambda i: -i["time"])[:40], "message": "" if items else "No matching headlines right now."}
        _cache[key] = (time.time(), res)
        return res
    except (requests.RequestException, ValueError) as e:
        return {"configured": True, "items": [], "message": f"News provider error: {e}"}
