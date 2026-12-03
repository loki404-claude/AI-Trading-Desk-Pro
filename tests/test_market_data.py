import time

import pytest

from services import market_data as md

NOW = int(time.time())


def _patch_cfg(monkeypatch, **kw):
    for k, v in kw.items():
        monkeypatch.setattr(md.Config, k, v)


def test_demo_candles_are_valid_and_clearly_labeled(cfg):
    candles = md.demo_candles("BTC/USD", "15m", 300)
    assert len(candles) == 300
    assert all(c["high"] >= max(c["open"], c["close"]) and c["low"] <= min(c["open"], c["close"]) for c in candles)
    res = md.get_candles("BTC/USD", "15m")
    assert res["meta"]["status"] == "simulated" and "DEMO" in res["meta"]["note"]


def test_unknown_symbol_or_timeframe_is_unavailable(cfg):
    assert md.get_candles("NOPE", "1H")["meta"]["status"] == "unavailable"
    assert md.get_candles("EUR/USD", "7m")["meta"]["status"] == "unavailable"


def test_provider_chain(monkeypatch):
    _patch_cfg(monkeypatch, MARKET_DATA_PROVIDER="auto", MARKET_DATA_API_KEY="")
    assert md.chain("BTC/USD") == ["binance", "yahoo"] and md.chain("EUR/USD") == ["yahoo"]
    _patch_cfg(monkeypatch, MARKET_DATA_API_KEY="k")
    assert md.chain("EUR/USD") == ["twelvedata", "yahoo"] and md.chain("ETH/USD") == ["binance", "twelvedata", "yahoo"]
    _patch_cfg(monkeypatch, MARKET_DATA_PROVIDER="mt5")
    assert md.chain("XAU/USD") == ["mt5", "yahoo"]
    _patch_cfg(monkeypatch, MARKET_DATA_PROVIDER="twelvedata", MARKET_DATA_API_KEY="")
    assert md.chain("XAU/USD") == ["demo"]               # no key -> never pretend it is live data


def test_binance_parses_and_falls_back_to_mirror(monkeypatch, fake):
    row = lambda t: [t * 1000, "1", "2", "0.5", "1.5", "10"]
    calls = []

    def get(url, **kw):
        calls.append(url)
        if "api.binance.com" in url:
            return fake(status=451)                       # geo-blocked
        return fake([row(NOW - 3600), row(NOW)])
    monkeypatch.setattr(md.requests, "get", get)
    out = md.bn_candles("BTC/USD", "1H")
    assert [c["close"] for c in out] == [1.5, 1.5] and len(calls) == 2 and "binance.vision" in calls[1]

    monkeypatch.setattr(md.requests, "get", lambda url, **kw: fake(status=500))
    with pytest.raises(md.ProviderError):
        md.bn_candles("BTC/USD", "1H")
    with pytest.raises(md.ProviderError):
        md.bn_candles("EUR/USD", "1H")


def _yahoo(ts, vol=True):
    q = {"open": [1.0] * len(ts), "high": [2.0] * len(ts), "low": [0.5] * len(ts), "close": [1.5] * len(ts)}
    if vol:
        q["volume"] = [10] * len(ts)
    return {"chart": {"result": [{"timestamp": ts, "indicators": {"quote": [q]}}]}}


def test_yahoo_skips_empty_candles_and_handles_missing_volume(monkeypatch, fake):
    data = _yahoo([NOW - 7200, NOW - 3600, NOW], vol=False)
    data["chart"]["result"][0]["indicators"]["quote"][0]["close"][1] = None      # Yahoo sends nulls
    monkeypatch.setattr(md.requests, "get", lambda url, **kw: fake(data))
    out = md.yh_candles("EUR/USD", "1H")
    assert len(out) == 2 and all(c["volume"] == 0 for c in out)


def test_yahoo_builds_4h_candles_from_hourly(monkeypatch, fake):
    base = NOW // 14400 * 14400 - 14400 * 2
    ts = [base + 3600 * i for i in range(8)]
    data = _yahoo(ts)
    q = data["chart"]["result"][0]["indicators"]["quote"][0]
    q["high"][2], q["low"][3], q["close"][3] = 9.0, 0.1, 1.9
    monkeypatch.setattr(md.requests, "get", lambda url, **kw: fake(data))
    out = md.yh_candles("EUR/USD", "4H")
    assert len(out) == 2 and out[0]["time"] == base
    assert (out[0]["open"], out[0]["high"], out[0]["low"], out[0]["close"], out[0]["volume"]) == (1.0, 9.0, 0.1, 1.9, 40)


def test_yahoo_errors_become_provider_errors(monkeypatch, fake):
    monkeypatch.setattr(md.requests, "get", lambda url, **kw: fake({"chart": {"result": None}}, status=404))
    with pytest.raises(md.ProviderError):
        md.yh_candles("EUR/USD", "1H")


def test_twelve_data_parsing_and_credit_counter(cfg, monkeypatch, fake):
    _patch_cfg(monkeypatch, MARKET_DATA_PROVIDER="twelvedata", MARKET_DATA_API_KEY="k", MARKET_DATA_DAILY=2)
    from database import db
    db.init_db()
    md._limiter.calls.clear()
    values = [{"datetime": "2026-12-01 11:00:00", "open": "2", "high": "3", "low": "1", "close": "2.5", "volume": "5"},
              {"datetime": "2026-12-01 10:00:00", "open": "1", "high": "2", "low": "0.5", "close": "1.5"}]
    monkeypatch.setattr(md.requests, "get", lambda url, **kw: fake({"values": values}))
    out = md.td_candles("EUR/USD", "1H")
    assert [c["close"] for c in out] == [1.5, 2.5] and out[0]["volume"] == 0   # sorted ascending
    assert md.td_usage() == 1
    md.td_candles("EUR/USD", "1H")
    with pytest.raises(md.ProviderError, match="daily limit"):
        md.td_candles("EUR/USD", "1H")                    # 3rd call exceeds the limit of 2
    monkeypatch.setattr(md.requests, "get", lambda url, **kw: fake({"status": "error", "message": "bad key"}))
    _patch_cfg(monkeypatch, MARKET_DATA_DAILY=50)
    with pytest.raises(md.ProviderError, match="bad key"):
        md.td_candles("EUR/USD", "1H")


def test_fallback_order_cached_then_unavailable(cfg, monkeypatch, fake):
    _patch_cfg(monkeypatch, MARKET_DATA_PROVIDER="auto", MARKET_DATA_API_KEY="")
    good = _yahoo([NOW - 7200, NOW - 3600, NOW])
    monkeypatch.setattr(md.requests, "get", lambda url, **kw: fake(good))
    first = md.get_candles("EUR/USD", "1H")
    assert first["meta"]["provider"] == "yahoo" and first["meta"]["status"] == "delayed" and len(first["candles"]) == 3
    # provider dies and the cache expires -> old data is shown but clearly labeled
    monkeypatch.setattr(md.requests, "get", lambda url, **kw: fake(status=500))
    md._cache[("yahoo", "EUR/USD", "1H")]["ts"] -= 10_000
    second = md.get_candles("EUR/USD", "1H")
    assert second["meta"]["status"] == "cached" and len(second["candles"]) == 3
    # nothing cached at all -> unavailable, never invented
    md._cache.clear()
    third = md.get_candles("EUR/USD", "1H")
    assert third["candles"] == [] and third["meta"]["status"] == "unavailable" and "Yahoo" in third["meta"]["note"]


def test_quote_math_and_watchlist_do_not_crash_on_failure(cfg, monkeypatch, fake):
    q = md.get_quote("XAU/USD")                                          # demo mode
    assert q["price"] > 0 and abs(q["change"] - (q["price"] - q["prev_close"])) < 1e-9 and q["meta"]["status"] == "simulated"
    _patch_cfg(monkeypatch, MARKET_DATA_PROVIDER="yahoo")
    monkeypatch.setattr(md.requests, "get", lambda url, **kw: fake(status=500))
    md._cache.clear()
    quotes = md.get_quotes(["EUR/USD", "XAU/USD"])
    assert all("error" in v for v in quotes.values())


@pytest.mark.parametrize("payload", [None, [], "oops", {"chart": []}, {"chart": {"result": [{}]}}, {"chart": {"result": [{"indicators": {}}]}}])
def test_weird_provider_payloads_never_crash(cfg, monkeypatch, fake, payload):
    _patch_cfg(monkeypatch, MARKET_DATA_PROVIDER="yahoo")
    monkeypatch.setattr(md.requests, "get", lambda url, **kw: fake(payload))
    res = md.get_candles("EUR/USD", "1H")
    assert res["candles"] == [] and res["meta"]["status"] == "unavailable"


def test_unexpected_exception_in_a_provider_falls_through(cfg, monkeypatch):
    _patch_cfg(monkeypatch, MARKET_DATA_PROVIDER="yahoo")
    monkeypatch.setattr(md, "yh_candles", lambda s, t: 1 / 0)
    res = md.get_candles("EUR/USD", "1H")
    assert res["meta"]["status"] == "unavailable" and "ZeroDivisionError" in res["meta"]["note"]


def test_twelve_data_bad_shape(cfg, monkeypatch, fake):
    _patch_cfg(monkeypatch, MARKET_DATA_PROVIDER="twelvedata", MARKET_DATA_API_KEY="k", MARKET_DATA_DAILY=50)
    from database import db
    db.init_db()
    md._limiter.calls.clear()
    monkeypatch.setattr(md.requests, "get", lambda url, **kw: fake([1, 2]))
    with pytest.raises(md.ProviderError):
        md.td_candles("EUR/USD", "1H")


@pytest.mark.parametrize("symbol", ["EUR/USD", "USD/JPY", "XAU/USD", "BTC/USD", "US30"])
def test_demo_data_agrees_across_timeframes(symbol):
    base = md.DEMO_BASE[symbol]
    for tf in md.TF:
        candles = md.demo_candles(symbol, tf, 300)
        assert abs(candles[-1]["open"] / base - 1) < 0.001, (tf, candles[-1])          # last candle opens at the base price
        assert abs(candles[-1]["close"] / base - 1) < 0.06
        assert all(c["high"] >= max(c["open"], c["close"]) and c["low"] <= min(c["open"], c["close"]) for c in candles)
        assert all(c["low"] > 0 for c in candles)


def test_demo_daily_change_is_realistic(cfg):
    for symbol in ("XAU/USD", "EUR/USD", "BTC/USD"):
        assert abs(md.get_quote(symbol)["change_pct"]) < 8
