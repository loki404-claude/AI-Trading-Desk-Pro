import math
import random

from services import market_data as md
from services import technical_analysis as ta


def test_sma_and_ema_basics():
    assert ta.sma([1, 2, 3, 4], 2) == [None, 1.5, 2.5, 3.5]
    out = ta.ema([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 3)
    assert out[:2] == [None, None] and out[2] == 2          # seed = SMA of first 3 values
    assert math.isclose(out[3], 3.0)                         # 4*0.5 + 2*0.5
    assert ta.ema([1, 2], 5) == [None, None]                 # not enough data -> nothing invented


def test_rsi_extremes_and_range():
    assert ta.rsi(list(range(1, 40)))[-1] == 100.0
    assert math.isclose(ta.rsi(list(range(40, 1, -1)))[-1], 0.0, abs_tol=1e-9)
    rnd = random.Random(1)
    walk, p = [], 100.0
    for _ in range(300):
        p *= math.exp(rnd.gauss(0, 0.01)); walk.append(p)
    assert all(0 <= v <= 100 for v in ta.rsi(walk) if v is not None)


def test_rsi_matches_textbook_wilder_example():
    # Classic StockCharts RSI worksheet: first RSI(14) value is ~70.5
    closes = [44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84, 46.08, 45.89, 46.03, 45.61, 46.28, 46.28]
    assert math.isclose(ta.rsi(closes)[14], 70.5, abs_tol=0.5)


def test_atr_on_constant_range():
    candles = [{"time": i, "open": 10, "high": 11, "low": 9, "close": 10, "volume": 1} for i in range(40)]
    assert math.isclose(ta.atr(candles)[-1], 2.0)


def test_bollinger_flat_price_has_zero_width():
    up, mid, lo = ta.bollinger([5.0] * 30)
    assert up[-1] == mid[-1] == lo[-1] == 5.0


def test_macd_series_are_aligned():
    vals = [100 + math.sin(i / 5) * 3 + i * 0.1 for i in range(120)]
    line, sig, hist = ta.macd(vals)
    assert len(line) == len(sig) == len(hist) == len(vals)
    assert hist[-1] is not None and math.isclose(hist[-1], line[-1] - sig[-1])


def test_analyze_needs_enough_candles():
    res = ta.analyze(md.demo_candles("EUR/USD", "1H", 10))
    assert res["ok"] is False and "30" in res["reason"]


def test_analyze_on_demo_data_is_complete():
    res = ta.analyze(md.demo_candles("XAU/USD", "1H", 300))
    assert res["ok"]
    latest, states = res["latest"], res["states"]
    for key in ("ema20", "ema50", "ema200", "rsi", "macd", "atr", "bb_upper"):
        assert latest[key] is not None
    assert states["rsi"] in {"overbought", "oversold", "bullish", "bearish", "neutral"}
    assert set(res["summary"]) == {"trend", "momentum", "volatility"}
    assert len(res["series"]["ema20"]) == 300 - 19
