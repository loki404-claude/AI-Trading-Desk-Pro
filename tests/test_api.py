import io

import pytest

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
PAGES = ["/", "/charts", "/analysis", "/ai-analyst", "/ai-chat", "/risk", "/journal", "/news", "/settings"]
TRADE = {"asset": "XAU/USD", "direction": "long", "entry": "2350", "exit_price": "2370", "stop_loss": "2340",
         "take_profit": "2380", "trade_date": "2026-12-02", "result": "win", "setup": "Breakout", "notes": "<b>note</b>"}


def post_trade(client, **over):
    data = {**TRADE, **over}
    if "screenshot" in over and not isinstance(over["screenshot"], tuple):
        data.pop("screenshot")
    return client.post("/api/journal", data=data, content_type="multipart/form-data")


@pytest.mark.parametrize("url", PAGES)
def test_every_page_renders(client, url):
    r = client.get(url)
    assert r.status_code == 200 and b"AI TRADING DESK PRO" in r.data


def test_no_page_depends_on_a_cdn_for_scripts(client):
    for url in PAGES:
        html = client.get(url).get_data(as_text=True)
        assert "cdn.jsdelivr" not in html and "unpkg.com" not in html
    assert client.get("/static/vendor/lightweight-charts.standalone.production.js").status_code == 200
    assert client.get("/static/vendor/marked.min.js").status_code == 200
    assert client.get("/static/vendor/purify.min.js").status_code == 200


@pytest.mark.parametrize("tf", ["1m", "5m", "15m", "30m", "1H", "4H", "1D", "1W"])
def test_analysis_for_every_timeframe(client, tf):
    j = client.get(f"/api/analysis?symbol=EUR/USD&tf={tf}").get_json()
    assert j["meta"]["status"] == "simulated" and len(j["candles"]) == 300
    assert j["indicators"]["ok"] and j["sr"] is not None


def test_bad_inputs_get_400(client):
    assert client.get("/api/analysis?symbol=XXX&tf=1H").status_code == 400
    assert client.get("/api/analysis?symbol=EUR/USD&tf=9s").status_code == 400
    assert client.get("/api/quote?symbol=XXX").status_code == 400
    assert client.post("/api/favorites", json={"symbol": "XXX"}).status_code == 400
    assert client.post("/api/ai/chat", json={"message": "", "symbol": "EUR/USD", "tf": "1H"}).status_code == 400
    assert client.post("/api/ai/chat", json={"message": "x" * 4001, "symbol": "EUR/USD", "tf": "1H"}).status_code == 400
    assert client.post("/api/risk", data="not json").status_code == 400


def test_quotes_and_watchlist_favorites(client):
    q = client.get("/api/quotes").get_json()
    assert len(q) == 20 and q["EUR/USD"]["price"] > 0
    assert client.post("/api/favorites", json={"symbol": "BTC/USD"}).get_json() == {"favorite": True}
    assert next(s for s in client.get("/api/symbols").get_json() if s["symbol"] == "BTC/USD")["favorite"] is True
    assert client.post("/api/favorites", json={"symbol": "BTC/USD"}).get_json() == {"favorite": False}


def test_risk_endpoint_and_user_limit(client):
    body = {"direction": "long", "balance": 10000, "risk_pct": 1, "entry": 2350, "stop_loss": 2340, "take_profit": 2370,
            "tick_size": 0.01, "tick_value": 1}
    assert client.post("/api/risk", json=body).get_json()["lots"] == 0.1
    assert client.post("/api/settings", json={"max_risk_pct": "0.5"}).status_code == 200
    assert any("risk limit" in w for w in client.post("/api/risk", json=body).get_json()["warnings"])


def test_settings_validation(client):
    assert client.post("/api/settings", json={"theme": "graphite", "refresh_seconds": "60"}).get_json()["theme"] == "graphite"
    for bad in ({"refresh_seconds": "5"}, {"refresh_seconds": "abc"}, {"theme": "neon"}, {"default_symbol": "XXX"}, {"max_risk_pct": "0"}):
        assert client.post("/api/settings", json=bad).status_code == 400, bad


def test_status_never_returns_secret_keys(client, monkeypatch):
    import config
    monkeypatch.setenv("GEMINI_API_KEY", "SECRET-GEMINI-123")
    monkeypatch.setattr(config.Config, "MARKET_DATA_API_KEY", "SECRET-TD-456")
    monkeypatch.setattr(config.Config, "NEWS_API_KEY", "SECRET-NEWS-789")
    text = client.get("/api/status").get_data(as_text=True) + client.get("/api/ai/models").get_data(as_text=True)
    assert "SECRET" not in text and '"configured":true' in text.replace(" ", "")


def test_ai_without_key_is_a_clean_502(client):
    r = client.post("/api/ai/analyze", json={"symbol": "EUR/USD", "tf": "1H"})
    assert r.status_code == 502 and "No AI key" in r.get_json()["error"]
    assert client.post("/api/ai/analyze", json={"symbol": "nope", "tf": "1H"}).status_code == 400
    assert client.get("/api/ai/history").get_json() == []
    assert client.delete("/api/ai/history").get_json() == {"ok": True}


def test_journal_lifecycle_and_stats(client):
    assert post_trade(client).status_code == 200
    assert post_trade(client, exit_price="2335", result="loss", trade_date="2026-12-03").status_code == 200
    assert post_trade(client, result="open", exit_price="", trade_date="2026-12-04").status_code == 200
    rows = client.get("/api/journal").get_json()
    assert [t["trade_date"] for t in rows] == ["2026-12-04", "2026-12-03", "2026-12-02"]       # newest first
    by_date = {t["trade_date"]: t for t in rows}
    assert by_date["2026-12-02"]["r"] == 2.0 and by_date["2026-12-02"]["planned_rr"] == 3.0
    assert by_date["2026-12-03"]["r"] == -1.5 and by_date["2026-12-04"]["r"] is None
    st = client.get("/api/journal/stats").get_json()
    assert (st["closed"], st["wins"], st["losses"], st["win_rate"], st["total_r"]) == (2, 1, 1, 50.0, 0.5)
    assert client.get("/api/journal?result=win").get_json()[0]["trade_date"] == "2026-12-02"
    assert client.get("/api/journal?month=2026-12").get_json().__len__() == 3
    assert client.delete(f"/api/journal/{rows[0]['id']}").get_json() == {"ok": True}
    assert len(client.get("/api/journal").get_json()) == 2


@pytest.mark.parametrize("over", [{"asset": "XXX"}, {"direction": "sideways"}, {"entry": "0"}, {"entry": "nan"}, {"entry": ""},
                                  {"trade_date": "02/12/2026"}, {"result": "great"}, {"stop_loss": "abc"}])
def test_journal_rejects_bad_input(client, over):
    assert post_trade(client, **over).status_code == 400
    assert client.get("/api/journal").get_json() == []


def test_screenshot_upload_security(client, cfg):
    ok = post_trade(client, screenshot=(io.BytesIO(PNG), "../../evil.png"))
    assert ok.status_code == 200
    name = client.get("/api/journal").get_json()[0]["screenshot"]
    assert name.endswith(".png") and "/" not in name and (cfg.UPLOAD_DIR / name).is_file()
    assert client.get(f"/uploads/{name}").status_code == 200
    for evil in ("..%2f..%2fapp.py", "..\\app.py", "%2e%2e/app.py"):
        assert client.get(f"/uploads/{evil}").status_code in (404, 308)
    for bad in (b"<?php system($_GET[0]); ?>", b"GIF89a....", b"RIFFxxxxAVI "):
        r = post_trade(client, screenshot=(io.BytesIO(bad), "x.png"))
        assert r.status_code == 400, bad
    big = post_trade(client, screenshot=(io.BytesIO(PNG + b"0" * (3 * 1024 * 1024)), "big.png"))
    assert big.status_code == 400 and "3 MB" in big.get_json()["error"]
    tid = client.get("/api/journal").get_json()[0]["id"]
    client.delete(f"/api/journal/{tid}")
    assert not (cfg.UPLOAD_DIR / name).exists()                  # the file is removed with the trade


def test_stored_html_is_returned_as_data_only(client):
    post_trade(client, notes="<script>alert(1)</script>", setup="<img src=x onerror=alert(1)>")
    r = client.get("/api/journal")
    assert r.mimetype == "application/json" and r.headers["X-Content-Type-Options"] == "nosniff"


def test_chat_history_roundtrip_with_mocked_ai(client, monkeypatch, fake):
    from services import ai_service
    monkeypatch.setenv("GROQ_API_KEY", "k")
    monkeypatch.setenv("GROQ_MODEL_1", "m1")
    monkeypatch.setattr(ai_service.requests, "post", lambda url, **kw: fake({"choices": [{"message": {"content": "**hi**"}}]}))
    r = client.post("/api/ai/chat", json={"message": "hello", "symbol": "EUR/USD", "tf": "1H"})
    assert r.status_code == 200 and r.get_json()["text"] == "**hi**"
    assert [m["role"] for m in client.get("/api/ai/history").get_json()] == ["user", "assistant"]
    assert client.post("/api/ai/analyze", json={"symbol": "EUR/USD", "tf": "1H", "lang": "Klingon"}).status_code == 200


def test_config_survives_typos(monkeypatch):
    import config
    monkeypatch.setenv("PORT", "50oo")
    assert config.env_int("PORT", 5000) == 5000
    monkeypatch.setenv("PORT", " 5001 ")
    assert config.env_int("PORT", 5000) == 5001
    monkeypatch.setenv("GROQ_API_KEY", '"quoted-key"')
    assert config.env("GROQ_API_KEY") == "quoted-key"
