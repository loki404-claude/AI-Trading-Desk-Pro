from services import news_service as ns


def test_no_key_is_a_clear_message_not_fake_news(monkeypatch):
    monkeypatch.setattr(ns.Config, "NEWS_API_KEY", "")
    res = ns.get_news()
    assert res["configured"] is False and res["items"] == [] and "NEWS_API_KEY" in res["message"]


def test_finnhub_filters_by_asset(monkeypatch, fake):
    monkeypatch.setattr(ns.Config, "NEWS_API_KEY", "k")
    monkeypatch.setattr(ns.Config, "NEWS_PROVIDER", "finnhub")
    ns._cache.clear()
    items = [{"headline": "Gold climbs on weak dollar", "source": "A", "url": "https://a", "datetime": 200, "summary": ""},
             {"headline": "Tech earnings", "source": "B", "url": "https://b", "datetime": 100, "summary": "stocks"}]
    monkeypatch.setattr(ns.requests, "get", lambda url, **kw: fake(items))
    gold = ns.get_news("XAU/USD")
    assert [i["headline"] for i in gold["items"]] == ["Gold climbs on weak dollar"]
    assert len(ns.get_news()["items"]) == 2 and ns.get_news()["items"][0]["time"] == 200      # newest first


def test_newsapi_and_errors(monkeypatch, fake):
    monkeypatch.setattr(ns.Config, "NEWS_API_KEY", "k")
    monkeypatch.setattr(ns.Config, "NEWS_PROVIDER", "newsapi")
    ns._cache.clear()
    art = {"title": "Bitcoin up", "source": {"name": "S"}, "url": "https://x", "publishedAt": "2026-12-01T10:00:00Z", "description": "d"}
    monkeypatch.setattr(ns.requests, "get", lambda url, **kw: fake({"articles": [art]}))
    assert ns.get_news("BTC/USD")["items"][0]["headline"] == "Bitcoin up"
    ns._cache.clear()
    monkeypatch.setattr(ns.requests, "get", lambda url, **kw: fake({"message": "apiKey invalid"}, status=401))
    res = ns.get_news("BTC/USD")
    assert res["items"] == [] and "apiKey invalid" in res["message"]
