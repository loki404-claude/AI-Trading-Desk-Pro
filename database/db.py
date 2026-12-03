"""Tiny SQLite helper (no ORM, easy for beginners)."""
import sqlite3
from config import Config
from database.models import SCHEMA, DEFAULT_SETTINGS


def conn():
    Config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(Config.DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    Config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    with conn() as c:
        c.executescript(SCHEMA)
        for k, v in DEFAULT_SETTINGS.items():
            c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))


def query(sql, args=(), one=False):
    c = conn()
    try:
        rows = [dict(r) for r in c.execute(sql, args).fetchall()]
    finally:
        c.close()
    return (rows[0] if rows else None) if one else rows


def execute(sql, args=()):
    c = conn()
    try:
        cur = c.execute(sql, args)
        c.commit()
        return cur.lastrowid
    finally:
        c.close()


def get_settings():
    return {r["key"]: r["value"] for r in query("SELECT key,value FROM settings")}


def set_setting(key, value):
    execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)))
