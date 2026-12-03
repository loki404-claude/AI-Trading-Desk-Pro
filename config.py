"""Central configuration. All secrets come from .env (never hardcoded)."""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", encoding="utf-8-sig")  # utf-8-sig: Notepad may add an invisible BOM


def env(key, default=""):
    return (os.getenv(key, default) or "").strip().strip('"').strip("'")


def env_int(key, default):
    """Integer setting; a typo in .env falls back to the default instead of crashing the app."""
    try:
        return int(float(env(key) or default))
    except ValueError:
        return default


class Config:
    SECRET_KEY = env("FLASK_SECRET_KEY") or "dev-only-change-me"
    DEBUG = env("DEBUG", "False").lower() == "true"
    PORT = env_int("PORT", 5000)
    DB_PATH = BASE_DIR / "instance" / "trading_desk.db"
    UPLOAD_DIR = BASE_DIR / "instance" / "uploads"
    MAX_CONTENT_LENGTH = 4 * 1024 * 1024  # 4 MB upload limit
    MARKET_DATA_PROVIDER = env("MARKET_DATA_PROVIDER", "auto").lower()
    MARKET_DATA_API_KEY = env("MARKET_DATA_API_KEY")
    MARKET_DATA_RATE = env_int("MARKET_DATA_RATE_PER_MIN", 8)
    MARKET_DATA_DAILY = env_int("MARKET_DATA_DAILY_LIMIT", 700)  # stay under the free 800/day
    MT5_LOGIN = env("MT5_LOGIN")
    MT5_PASSWORD = env("MT5_PASSWORD")
    MT5_SERVER = env("MT5_SERVER")
    MT5_PATH = env("MT5_PATH")
    MT5_SYMBOL_MAP = env("MT5_SYMBOL_MAP")  # e.g. XAU/USD=GOLD,US30=DJ30
    MT5_UTC_OFFSET = env("MT5_UTC_OFFSET_HOURS", "auto").lower()
    NEWS_PROVIDER = env("NEWS_PROVIDER", "finnhub").lower()
    NEWS_API_KEY = env("NEWS_API_KEY")


def ai_providers():
    """Return {provider: {base_url, key, models[]}} for every provider with a key."""
    out = {}
    for name, base_default in (("GEMINI", "https://generativelanguage.googleapis.com/v1beta/openai"),
                               ("GROQ", "https://api.groq.com/openai/v1")):
        key = env(f"{name}_API_KEY")
        models = [env(f"{name}_MODEL_{i}") for i in (1, 2, 3) if env(f"{name}_MODEL_{i}")]
        out[name.lower()] = {"base_url": env(f"{name}_BASE_URL", base_default).rstrip("/"),
                             "key": key, "models": models}
    if env("AI_BASE_URL") and env("AI_MODEL"):
        out["custom"] = {"base_url": env("AI_BASE_URL").rstrip("/"), "key": env("AI_API_KEY"),
                         "models": [env("AI_MODEL")]}
    return out


# Assets: "td" = symbol used by Twelve Data (None = not supported by that provider).
# Edit freely - not every provider supports every symbol (indices often need a paid plan).
SYMBOLS = [
    *[{"symbol": s, "name": s, "category": "Forex", "td": s} for s in
      ("EUR/USD", "GBP/USD", "USD/JPY", "USD/CHF", "AUD/USD", "NZD/USD", "USD/CAD", "EUR/JPY", "GBP/JPY", "EUR/GBP")],
    {"symbol": "XAU/USD", "name": "Gold", "category": "Metals", "td": "XAU/USD"},
    {"symbol": "XAG/USD", "name": "Silver", "category": "Metals", "td": "XAG/USD"},
    {"symbol": "BTC/USD", "name": "Bitcoin", "category": "Crypto", "td": "BTC/USD"},
    {"symbol": "ETH/USD", "name": "Ethereum", "category": "Crypto", "td": "ETH/USD"},
    {"symbol": "SOL/USD", "name": "Solana", "category": "Crypto", "td": "SOL/USD"},
    {"symbol": "US30", "name": "Dow Jones 30", "category": "Indices", "td": "DJI"},
    {"symbol": "NAS100", "name": "Nasdaq 100", "category": "Indices", "td": "NDX"},
    {"symbol": "SPX500", "name": "S&P 500", "category": "Indices", "td": "SPX"},
    {"symbol": "GER40", "name": "DAX 40", "category": "Indices", "td": "DAX"},
    {"symbol": "UK100", "name": "FTSE 100", "category": "Indices", "td": "FTSE"},
]
SYMBOL_MAP = {s["symbol"]: s for s in SYMBOLS}

# Default contract specs for the risk calculator (user can edit in the UI).
# tick_value = profit/loss in ACCOUNT currency (assumed USD) per 1 lot per 1 tick.
CONTRACT_DEFAULTS = {
    "Forex": {"contract_size": 100000, "tick_size": 0.0001, "tick_value": 10.0,
              "note": "Pip value of 10 USD/lot is only valid for pairs quoted in USD."},
    "Forex-JPY": {"contract_size": 100000, "tick_size": 0.01, "tick_value": 6.5,
                  "note": "JPY pairs: pip value depends on current USD/JPY - adjust it."},
    "Metals-XAU": {"contract_size": 100, "tick_size": 0.01, "tick_value": 1.0, "note": "100 oz contract (broker dependent)."},
    "Metals-XAG": {"contract_size": 5000, "tick_size": 0.001, "tick_value": 5.0, "note": "5000 oz contract (broker dependent)."},
    "Crypto": {"contract_size": 1, "tick_size": 0.01, "tick_value": 0.01, "note": "1 unit per lot (broker dependent)."},
    "Indices": {"contract_size": 1, "tick_size": 1.0, "tick_value": 1.0, "note": "Index CFD specs vary a lot by broker."},
}
TIMEFRAMES = ["1m", "5m", "15m", "30m", "1H", "4H", "1D", "1W"]
