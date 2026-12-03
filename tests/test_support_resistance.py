from services import market_data as md
from services import support_resistance as sr


def _c(t, h, l, c=None):
    c = (h + l) / 2 if c is None else c
    return {"time": t, "open": c, "high": h, "low": l, "close": c, "volume": 1}


def test_swings_find_obvious_pivots():
    highs = [10, 11, 12, 13, 14, 20, 14, 13, 12, 11, 10]
    candles = [_c(i, h, h - 1) for i, h in enumerate(highs)]
    hs, _ = sr.swings(candles, k=5)
    assert hs == [(20, 5)]


def test_cluster_merges_close_points_only():
    zones = sr.cluster([(100.0, 1), (100.2, 2), (110.0, 3)], tol=0.5)
    assert [len(z) for z in zones] == [2, 1]


def test_key_levels_use_classic_pivot_formulas():
    daily = [_c(1, 105, 95, 100), _c(2, 110, 90, 100), _c(3, 102, 98, 100)]
    out = sr.compute(md.demo_candles("EUR/USD", "1H", 120), "1H", daily, atr_value=0.001)
    lv = {k["name"]: k["price"] for k in out["key_levels"]}
    assert lv["Pivot (P)"] == 100 and lv["R1"] == 110 and lv["S1"] == 90 and lv["R2"] == 120 and lv["S2"] == 80


def test_zone_type_follows_price_position():
    candles = md.demo_candles("XAU/USD", "1H", 300)
    price = candles[-1]["close"]
    for z in sr.compute(candles, "1H", None, 5.0)["zones"]:
        assert (z["type"] == "resistance") == (z["mid"] > price)
        assert z["low"] <= z["mid"] <= z["high"] and 0 < z["strength"] <= 100


def test_too_few_candles_is_reported_not_faked():
    out = sr.compute(md.demo_candles("EUR/USD", "1H", 10), "1H")
    assert out["zones"] == [] and "Not enough" in out["note"]
