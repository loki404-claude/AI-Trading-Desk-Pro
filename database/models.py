"""SQLite schema. Tables are created automatically on startup."""
SCHEMA = """
CREATE TABLE IF NOT EXISTS journal (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  asset TEXT NOT NULL, direction TEXT NOT NULL,
  entry REAL NOT NULL, exit_price REAL, stop_loss REAL, take_profit REAL,
  trade_date TEXT NOT NULL, timeframe TEXT, setup TEXT, risk_pct REAL,
  result TEXT NOT NULL DEFAULT 'open', notes TEXT, screenshot TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS watchlist (symbol TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS chat_history (
  id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL, content TEXT NOT NULL,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""
DEFAULT_SETTINGS = {"default_symbol": "XAU/USD", "default_tf": "1H", "theme": "dark",
                    "refresh_seconds": "30", "favorites_only": "0", "max_risk_pct": "2"}
