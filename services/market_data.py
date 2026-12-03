"""Market data providers behind one small interface.

Statuses returned to the UI:
  realtime | delayed | cached | simulated | unavailable
Demo data is ALWAYS labeled "simulated". Nothing is invented when a real provider fails.
"""
import itertools
import math
import os
import struct
import random
import threading
import time
import zlib
from datetime import datetime, timezone

import requests

from config import Config, SYMBOL_MAP
from database import db

# tf -> (Twelve Data interval, seconds per candle, cache seconds)
TF = {"1m": ("1min", 60, 55), "5m": ("5min", 300, 120), "15m": ("15min", 900, 240), "30m": ("30min", 1800, 300),
      "1H": ("1h", 3600, 600), "4H": ("4h", 14400, 900), "1D": ("1day", 86400, 1800), "1W": ("1week", 604800, 3600)}


class ProviderError(Exception):
    pass


class RateLimiter:
    """Allows at most n calls per `per` seconds (protects free API plans)."""
    def __init__(self, n, per=60):
        self.n, self.per, self.calls, self.lock = n, per, [], threading.Lock()

    def remaining(self):
        with self.lock:
            now = time.time()
            return self.n - len([t for t in self.calls if now - t < self.per])

    def take(self):
        with self.lock:
            now = time.time()
            self.calls = [t for t in self.calls if now - t < self.per]
            if len(self.calls) < self.n:
                self.calls.append(now)
                return True
            return False


_cache, _limiter = {}, RateLimiter(Config.MARKET_DATA_RATE)


def _now():
    return int(time.time())


def _round(p):
    return round(p, 2 if p >= 1000 else 3 if p >= 100 else 5)


# ---------------------------------------------------------------- demo provider
DEMO_BASE = {"EUR/USD": 1.08, "GBP/USD": 1.27, "USD/JPY": 150.0, "USD/CHF": 0.88, "AUD/USD": 0.66, "NZD/USD": 0.61,
             "USD/CAD": 1.36, "EUR/JPY": 162.0, "GBP/JPY": 190.0, "EUR/GBP": 0.85, "XAU/USD": 2350.0,
             "XAG/USD": 28.0, "BTC/USD": 65000.0, "ETH/USD": 3300.0, "SOL/USD": 150.0, "US30": 39000.0,
             "NAS100": 18000.0, "SPX500": 5300.0, "GER40": 18500.0, "UK100": 8200.0}
DEMO_VOL = {"Forex": 0.005, "Metals": 0.011, "Crypto": 0.03, "Indices": 0.009}  # approx daily volatility


def demo_candles(symbol, tf, limit):
    step = TF[tf][1]
    cat = SYMBOL_MAP.get(symbol, {}).get("category", "Forex")
    vol = DEMO_VOL.get(cat, 0.01) * math.sqrt(step / 86400.0)
    end = _now() // step * step
    base = DEMO_BASE.get(symbol, 100.0)
    price, out = base, []
    for i in range(limit):
        t = end - (limit - 1 - i) * step
        rng = random.Random(zlib.crc32(f"{symbol}|{tf}|{t}".encode()))
        o = price
        c = o * math.exp(rng.gauss(0, vol))
        if i == limit - 1:  # last candle drifts a little so the demo looks alive
            c = o * math.exp(random.Random(zlib.crc32(f"{symbol}{_now() // 5}".encode())).gauss(0, vol * 0.4))
        h = max(o, c) * (1 + abs(rng.gauss(0, vol * 0.35)))
        l = min(o, c) * (1 - abs(rng.gauss(0, vol * 0.35)))
        out.append({"time": t, "open": o, "high": h, "low": l, "close": c, "volume": int(500 + abs(rng.gauss(0, 1)) * 1000)})
        price = c
    # Every timeframe is its own random walk; rescale so the LAST candle opens at the symbol's base price. Then the
    # 1m...1W charts, the daily change and the key levels all agree with each other (returns/indicators unchanged).
    k = base / out[-1]["open"]
    for c in out:
        for f in ("open", "high", "low", "close"):
            c[f] = _round(c[f] * k)
    return out


# ---------------------------------------------------------------- Twelve Data (credit-limited)
def _usage_take():
    """Count Twelve Data credits per UTC day (saved in the DB so restarts do not reset it)."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    row = db.query("SELECT value FROM settings WHERE key='td_usage'", one=True)
    day, n = (row["value"].split("|") + ["0"])[:2] if row else ("", "0")
    n = int(n) if day == today else 0
    if n >= Config.MARKET_DATA_DAILY:
        raise ProviderError(f"Twelve Data daily limit reached ({n}/{Config.MARKET_DATA_DAILY} used by this app, resets 00:00 UTC)")
    if not _limiter.take():
        raise ProviderError("Twelve Data per-minute limit reached")
    db.set_setting("td_usage", f"{today}|{n + 1}")


def td_usage():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    row = db.query("SELECT value FROM settings WHERE key='td_usage'", one=True)
    day, n = (row["value"].split("|") + ["0"])[:2] if row else ("", "0")
    return int(n) if day == today else 0


def td_candles(symbol, tf):
    info = SYMBOL_MAP.get(symbol)
    if not info or not info.get("td"):
        raise ProviderError(f"{symbol} not mapped for Twelve Data")
    _usage_take()
    try:
        j = requests.get("https://api.twelvedata.com/time_series", timeout=12, params={
            "symbol": info["td"], "interval": TF[tf][0], "outputsize": 300, "timezone": "UTC", "order": "asc",
            "apikey": Config.MARKET_DATA_API_KEY}).json()
    except (requests.RequestException, ValueError):
        raise ProviderError("Twelve Data network error")
    if not isinstance(j, dict):
        raise ProviderError("Twelve Data sent an unexpected data format")
    if j.get("status") == "error":
        raise ProviderError(str(j.get("message", "provider error"))[:160])
    out = []
    for v in j.get("values") or []:
        try:
            fmt = "%Y-%m-%d %H:%M:%S" if " " in v["datetime"] else "%Y-%m-%d"
            out.append({"time": int(datetime.strptime(v["datetime"], fmt).replace(tzinfo=timezone.utc).timestamp()),
                        "open": float(v["open"]), "high": float(v["high"]), "low": float(v["low"]),
                        "close": float(v["close"]), "volume": float(v.get("volume") or 0)})
        except (KeyError, ValueError):
            continue
    if not out:
        raise ProviderError("no candles returned")
    return sorted(out, key=lambda c: c["time"])


# ---------------------------------------------------------------- Binance (crypto, public, no key, no credits)
BN = {"BTC/USD": "BTCUSDT", "ETH/USD": "ETHUSDT", "SOL/USD": "SOLUSDT"}
BN_INT = {"1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m", "1H": "1h", "4H": "4h", "1D": "1d", "1W": "1w"}


# api.binance.com is blocked in some countries; data-api.binance.vision is Binance's public market-data mirror
BN_HOSTS = ("https://api.binance.com", "https://data-api.binance.vision")


def bn_candles(symbol, tf):
    if symbol not in BN:
        raise ProviderError("not a Binance symbol")
    problem = "Binance network error"
    for host in BN_HOSTS:
        try:
            r = requests.get(host + "/api/v3/klines", timeout=10,
                             params={"symbol": BN[symbol], "interval": BN_INT[tf], "limit": 300})
        except requests.RequestException:
            continue
        if r.status_code != 200:
            problem = f"Binance HTTP {r.status_code}"
            continue
        try:
            return [{"time": k[0] // 1000, "open": float(k[1]), "high": float(k[2]), "low": float(k[3]), "close": float(k[4]),
                     "volume": float(k[5])} for k in r.json()]
        except (ValueError, TypeError, IndexError):
            problem = "Binance returned unexpected data"
    raise ProviderError(problem)


# ---------------------------------------------------------------- Yahoo Finance (UNOFFICIAL, no key)
YH_SPECIAL = {"XAU/USD": "GC=F", "XAG/USD": "SI=F", "US30": "^DJI", "NAS100": "^NDX", "SPX500": "^GSPC", "GER40": "^GDAXI", "UK100": "^FTSE"}
YH_INT = {"1m": ("1m", "5d"), "5m": ("5m", "30d"), "15m": ("15m", "30d"), "30m": ("30m", "30d"), "1H": ("60m", "90d"),
          "4H": ("60m", "180d"), "1D": ("1d", "2y"), "1W": ("1wk", "10y")}


def yh_candles(symbol, tf):
    cat = SYMBOL_MAP[symbol]["category"]
    ys = YH_SPECIAL.get(symbol) or (symbol.replace("/", "") + "=X" if cat == "Forex" else symbol.replace("/", "-"))
    iv, rg = YH_INT[tf]
    try:
        r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{ys}", params={"interval": iv, "range": rg},
                         headers={"User-Agent": "Mozilla/5.0"}, timeout=12)
        body = r.json()
    except (requests.RequestException, ValueError):
        raise ProviderError("Yahoo network error")
    res = (body.get("chart") or {}).get("result") if isinstance(body, dict) else None
    if r.status_code != 200 or not res:
        raise ProviderError(f"Yahoo has no data for {ys} (HTTP {r.status_code})")
    try:
        q = res[0]["indicators"]["quote"][0]
        stamps, opens, highs, lows, closes = res[0].get("timestamp") or [], q["open"], q["high"], q["low"], q["close"]
    except (KeyError, IndexError, TypeError):
        raise ProviderError(f"Yahoo sent an unexpected data format for {ys}")
    rows = {}
    for t, o, h, l, c, v in zip(stamps, opens, highs, lows, closes, q.get("volume") or itertools.repeat(0)):
        if None in (o, h, l, c):
            continue
        if tf == "4H":  # Yahoo has no 4h: build it from 1h candles
            t = t // 14400 * 14400
            if t in rows:
                b = rows[t]; b["high"], b["low"], b["close"], b["volume"] = max(b["high"], h), min(b["low"], l), c, b["volume"] + (v or 0)
                continue
        rows[t] = {"time": t, "open": o, "high": h, "low": l, "close": c, "volume": v or 0}
    out = sorted(rows.values(), key=lambda x: x["time"])[-300:]
    if not out:
        raise ProviderError("Yahoo returned no candles")
    return out


# ---------------------------------------------------------------- MetaTrader 5 (Windows, local terminal, READ-ONLY data)
try:
    import MetaTrader5 as _mt5
except Exception:  # not installed / not Windows
    _mt5 = None
_mt5_lock = threading.RLock()  # the MT5 library is not thread-safe
_mt5_names, _mt5_off = {}, {"v": None, "ts": 0, "known": False}
MT5_ALIASES = {"XAU/USD": ["XAUUSD", "GOLD"], "XAG/USD": ["XAGUSD", "SILVER"], "US30": ["US30", "DJ30", "DJI30", "WS30"],
               "NAS100": ["NAS100", "USTEC", "US100", "NDX100"], "SPX500": ["SPX500", "US500", "SP500"],
               "GER40": ["GER40", "DE40", "DAX40", "GER30"], "UK100": ["UK100", "FTSE100"]}


def _mt5_find_terminals():
    import glob
    pats = [r"C:\Program Files\*\terminal64.exe", r"C:\Program Files (x86)\*\terminal64.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\*\terminal64.exe"), os.path.expandvars(r"%PROGRAMFILES%\*\terminal64.exe")]
    return list(dict.fromkeys(f for p in pats for f in glob.glob(p)))


def _mt5_connect():
    if _mt5 is None:
        raise ProviderError("MetaTrader5 package not installed (needs Windows and Python 3.9-3.12: pip install MetaTrader5)")
    ti = _mt5.terminal_info()
    if ti is None:
        kw = {}
        if Config.MT5_LOGIN and Config.MT5_PASSWORD:
            try:
                kw.update(login=int(Config.MT5_LOGIN), password=Config.MT5_PASSWORD, server=Config.MT5_SERVER)
            except ValueError:
                raise ProviderError("MT5_LOGIN must be the numeric account number")
        # Try: your MT5_PATH, else automatic, else every terminal64.exe found in the usual install folders
        paths = [Config.MT5_PATH.strip('"')] if Config.MT5_PATH else [None] + _mt5_find_terminals()
        ok = False
        for path in paths:
            ok = _mt5.initialize(**(dict(kw, path=path) if path else kw))
            if ok:
                break
            _mt5.shutdown()
        if not ok:
            bits = struct.calcsize("P") * 8
            hint = " Python is 32-bit but MT5 is 64-bit: install 64-bit Python." if bits == 32 else ""
            raise ProviderError(f"Cannot connect to MT5 {_mt5.last_error()} - open MetaTrader 5, log in to your demo account, "
                                f"and set MT5_PATH in .env to your terminal64.exe.{hint}")
        ti = _mt5.terminal_info()
    if ti is not None and not ti.connected:
        raise ProviderError("MT5 is open but not connected to the broker server (check internet / login)")


def _mt5_name(symbol):
    """Find this asset's name at your broker (brokers use GOLD, XAUUSDm, US30.cash ...)."""
    if symbol in _mt5_names:
        if _mt5_names[symbol] is None:
            raise ProviderError(f"{symbol} not found at your MT5 broker (set MT5_SYMBOL_MAP in .env)")
        return _mt5_names[symbol]
    custom = dict(x.split("=", 1) for x in Config.MT5_SYMBOL_MAP.split(",") if "=" in x)
    names = [x.name for x in (_mt5.symbols_get() or [])]
    found = custom.get(symbol) if custom.get(symbol) in names else None
    for alias in MT5_ALIASES.get(symbol, [symbol.replace("/", "")]):
        if found:
            break
        found = alias if alias in names else None
        if not found:
            found = next(iter(sorted((n for n in names if n.upper().startswith(alias.upper())), key=len)), None)
    _mt5_names[symbol] = found
    return _mt5_name(symbol)


def _mt5_offset(name):
    """Broker candle times are in the broker's server time. Work out its UTC offset (changes with DST)."""
    if Config.MT5_UTC_OFFSET != "auto":
        _mt5_off["known"] = True
        return int(float(Config.MT5_UTC_OFFSET) * 3600)
    if _mt5_off["v"] is not None and time.time() - _mt5_off["ts"] < 600:
        return _mt5_off["v"]
    t = _mt5.symbol_info_tick(name)
    if t and t.time:
        d = t.time - time.time()
        step = round(d / 1800) * 1800
        if abs(d - step) < 120 and abs(step) <= 15 * 3600:  # fresh tick => difference is the offset
            _mt5_off.update(v=step, ts=time.time(), known=True)
            return step
    return _mt5_off["v"] or 0


def mt5_candles(symbol, tf):
    with _mt5_lock:
        _mt5_connect()
        name = _mt5_name(symbol)
        _mt5.symbol_select(name, True)
        frame = {"1m": _mt5.TIMEFRAME_M1, "5m": _mt5.TIMEFRAME_M5, "15m": _mt5.TIMEFRAME_M15, "30m": _mt5.TIMEFRAME_M30,
                 "1H": _mt5.TIMEFRAME_H1, "4H": _mt5.TIMEFRAME_H4, "1D": _mt5.TIMEFRAME_D1, "1W": _mt5.TIMEFRAME_W1}[tf]
        rates = _mt5.copy_rates_from_pos(name, frame, 0, 300)
        if rates is None or len(rates) == 0:
            time.sleep(0.6)  # first request after selecting a symbol may still be syncing history
            rates = _mt5.copy_rates_from_pos(name, frame, 0, 300)
        if rates is None or len(rates) == 0:
            raise ProviderError(f"MT5 returned no candles for {name} {_mt5.last_error()}")
        off = _mt5_offset(name)
    return [{"time": int(r["time"]) - off, "open": float(r["open"]), "high": float(r["high"]), "low": float(r["low"]),
             "close": float(r["close"]), "volume": float(r["tick_volume"])} for r in rates]


def mt5_tick(symbol):
    """Live bid/ask from the terminal (also gives the real spread)."""
    with _mt5_lock:
        _mt5_connect()
        t = _mt5.symbol_info_tick(_mt5_name(symbol))
    if not t or not t.bid:
        raise ProviderError("no tick")
    return {"bid": t.bid, "ask": t.ask, "spread": t.ask - t.bid}


def mt5_status():
    if _mt5 is None:
        return {"installed": False, "connected": False, "error": "MetaTrader5 package not installed (Windows only)"}
    try:
        with _mt5_lock:
            _mt5_connect()
            ai = _mt5.account_info()
        return {"installed": True, "connected": True, "server": getattr(ai, "server", ""), "demo": getattr(ai, "trade_mode", 1) == 0}
    except ProviderError as e:
        return {"installed": True, "connected": False, "error": str(e)}


# ---------------------------------------------------------------- routing: which providers to try, in order
def chain(symbol):
    mode, cat = Config.MARKET_DATA_PROVIDER, SYMBOL_MAP.get(symbol, {}).get("category")
    key = bool(Config.MARKET_DATA_API_KEY)
    if mode == "auto":
        return (["binance"] if cat == "Crypto" else []) + (["twelvedata"] if key else []) + ["yahoo"]
    if mode == "mt5":  # your broker first, free sources as backup for symbols the broker lacks
        return ["mt5"] + (["binance"] if cat == "Crypto" else []) + ["yahoo"]
    if mode == "twelvedata" and key:
        return ["twelvedata"]
    if mode in ("binance", "yahoo"):
        return [mode]
    return ["demo"]


def using_demo():
    return chain("EUR/USD") == ["demo"]


def provider_name():
    return "demo" if using_demo() else Config.MARKET_DATA_PROVIDER


def _fetch(prov, symbol, tf):
    if prov == "demo":
        return demo_candles(symbol, tf, 300)
    return {"twelvedata": td_candles, "binance": bn_candles, "yahoo": yh_candles, "mt5": mt5_candles}[prov](symbol, tf)


def _ttl(prov, tf):
    return 3 if prov == "mt5" else 10 if prov in ("binance", "demo") else TF[tf][2]


def _meta(prov, symbol, candles, tf, errors):
    age = _now() - candles[-1]["time"]
    if prov == "demo":
        return {"provider": "demo", "status": "simulated", "note": "DEMO MODE: simulated prices, not real market data."}
    status = "realtime" if age <= TF[tf][1] * 3 else "delayed"
    note = "" if status == "realtime" else f"Last candle is {age // 3600}h old (market closed or provider delay)."
    if prov == "yahoo":
        status = "delayed"
        fut = "Gold/silver here are futures prices (GC=F / SI=F), slightly different from spot. " if symbol in ("XAU/USD", "XAG/USD") else ""
        note = "Yahoo Finance (unofficial, free) - can be delayed. " + fut + note
    if prov == "mt5" and not _mt5_off["known"]:
        note += " Broker time offset unknown (market closed?) - candle times may be shifted; set MT5_UTC_OFFSET_HOURS in .env."
    if errors:
        note = (" | ".join(errors) + " -> using " + prov + ". " + note).strip()
    return {"provider": prov, "status": status, "note": note}


def get_candles(symbol, tf, limit=300, cache_only=False):
    """Return {"candles": [...], "meta": {...}}. Never raises. Tries each provider in the chain."""
    if symbol not in SYMBOL_MAP or tf not in TF:
        return {"candles": [], "meta": {"provider": provider_name(), "status": "unavailable", "note": "Unknown symbol or timeframe."}}
    provs, errors = chain(symbol), []
    for prov in provs:
        c = _cache.get((prov, symbol, tf))
        if c and (time.time() - c["ts"] < _ttl(prov, tf) or cache_only):
            return {"candles": c["data"]["candles"][-limit:], "meta": c["data"]["meta"]}
    if cache_only:
        return {"candles": [], "meta": {"provider": provs[0], "status": "unavailable", "note": "not loaded yet"}}
    for prov in provs:
        try:
            candles = _fetch(prov, symbol, tf)
            data = {"candles": candles, "meta": dict(_meta(prov, symbol, candles, tf, errors), fetched_at=_now())}
            _cache[(prov, symbol, tf)] = {"ts": time.time(), "data": data}
            return {"candles": candles[-limit:], "meta": data["meta"]}
        except ProviderError as e:
            errors.append(f"{prov}: {e}")
        except Exception as e:  # a provider bug must never take the whole page down: fall through to the next source
            errors.append(f"{prov}: unexpected {type(e).__name__}")
    for prov in provs:  # everything failed: show old data, clearly labeled
        c = _cache.get((prov, symbol, tf))
        if c:
            return {"candles": c["data"]["candles"][-limit:], "meta": dict(c["data"]["meta"], status="cached", note="Showing cached data. " + " | ".join(errors))}
    return {"candles": [], "meta": {"provider": provs[0], "status": "unavailable", "note": " | ".join(errors), "fetched_at": _now()}}


def _latest_price(symbol, fallback):
    """Newest close among already-downloaded candles of this symbol (costs no API credits)."""
    best = None
    for k, v in list(_cache.items()):
        if k[1] == symbol and v["data"]["candles"]:
            last = v["data"]["candles"][-1]
            if best is None or (last["time"], v["ts"]) > best[0]:
                best = ((last["time"], v["ts"]), last["close"])
    return best[1] if best else fallback


def get_quote(symbol, allow_fetch=True):
    """Daily stats from daily candles (cached 30 min) + newest price from any downloaded timeframe."""
    d = get_candles(symbol, "1D", cache_only=not allow_fetch)
    c = d["candles"]
    if len(c) < 2:
        if not allow_fetch and d["meta"]["status"] == "unavailable" and d["meta"]["note"] == "not loaded yet":
            return {"pending": True, "symbol": symbol}
        return {"symbol": symbol, "error": d["meta"].get("note") or "No data", "meta": d["meta"]}
    last, prev = c[-1], c[-2]
    price, spread = _latest_price(symbol, last["close"]), None
    if "mt5" in chain(symbol) and d["meta"]["provider"] == "mt5":
        try:
            tk = mt5_tick(symbol)
            price, spread = tk["bid"], tk["spread"]
        except ProviderError:
            pass
    return {"symbol": symbol, "price": price, "open": last["open"], "high": max(last["high"], price), "low": min(last["low"], price),
            "prev_close": prev["close"], "change": price - prev["close"], "change_pct": (price / prev["close"] - 1) * 100,
            "spread": spread, "meta": d["meta"]}


def get_quotes(symbols, refresh=False):
    """Watchlist. Credit-metered provider (Twelve Data) is only called when the user presses Refresh."""
    from concurrent.futures import ThreadPoolExecutor
    def one(s):
        costly = chain(s)[0] == "twelvedata"
        return s, get_quote(s, allow_fetch=(refresh or not costly))
    with ThreadPoolExecutor(6) as ex:
        return dict(ex.map(one, symbols))
