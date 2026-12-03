"""Support/Resistance estimates from historical OHLC. These are statistical zones, not guarantees."""

METHOD = ("Swing highs/lows are fractal pivots (a candle whose high/low is the extreme of the 5 candles on each side). "
          "Swings closer than 0.5 x ATR are merged into one zone; strength = number of touches (more touches = stronger, "
          "capped at 100). Zones above the current price are resistance, below are support. Daily key levels (previous day "
          "high/low/close, classic pivots) come from daily candles; 'weekly' levels use the last 5 completed daily candles. "
          "Levels are analytical estimates - price can break or ignore any of them.")


def swings(candles, k=5):
    highs, lows = [], []
    for i in range(k, len(candles) - k):
        w = candles[i - k:i + k + 1]
        if candles[i]["high"] == max(c["high"] for c in w):
            highs.append((candles[i]["high"], candles[i]["time"]))
        if candles[i]["low"] == min(c["low"] for c in w):
            lows.append((candles[i]["low"], candles[i]["time"]))
    return highs, lows


def cluster(points, tol):
    zones, cur = [], []
    for p in sorted(points):
        if cur and p[0] - cur[0][0] > tol:
            zones.append(cur)
            cur = []
        cur.append(p)
    if cur:
        zones.append(cur)
    return zones


def compute(candles, tf, daily=None, atr_value=None):
    if len(candles) < 30:
        return {"zones": [], "key_levels": [], "swing_highs": [], "swing_lows": [], "method": METHOD,
                "note": "Not enough candles for support/resistance."}
    price = candles[-1]["close"]
    tol = (atr_value or price * 0.0025) * 0.5
    hs, ls = swings(candles)
    zones = []
    for group in cluster(hs + ls, tol):
        lo, hi = min(p[0] for p in group), max(p[0] for p in group)
        pad = tol * 0.3
        mid = sum(p[0] for p in group) / len(group)
        touches = len(group)
        zones.append({"low": lo - pad, "high": hi + pad, "mid": mid, "touches": touches,
                      "strength": min(100, touches * 25), "last_touch": max(p[1] for p in group),
                      "type": "resistance" if mid > price else "support", "timeframe": tf})
    res = sorted([z for z in zones if z["type"] == "resistance"], key=lambda z: z["mid"])[:4]
    sup = sorted([z for z in zones if z["type"] == "support"], key=lambda z: -z["mid"])[:4]
    key = []
    d = daily or []
    if len(d) >= 2:
        pd = d[-2]
        key += [{"name": "Previous day high", "price": pd["high"]}, {"name": "Previous day low", "price": pd["low"]},
                {"name": "Previous day close", "price": pd["close"]}]
        p = (pd["high"] + pd["low"] + pd["close"]) / 3
        rng = pd["high"] - pd["low"]
        key += [{"name": "Pivot (P)", "price": p}, {"name": "R1", "price": 2 * p - pd["low"]},
                {"name": "R2", "price": p + rng}, {"name": "S1", "price": 2 * p - pd["high"]},
                {"name": "S2", "price": p - rng}]
    if len(d) >= 6:
        wk = d[-6:-1]
        key += [{"name": "Weekly high (last 5 daily candles)", "price": max(c["high"] for c in wk)},
                {"name": "Weekly low (last 5 daily candles)", "price": min(c["low"] for c in wk)}]
    for k in key:
        k["timeframe"] = "1D"
        k["type"] = "resistance" if k["price"] > price else "support"
    return {"zones": res + sup, "key_levels": key, "method": METHOD,
            "swing_highs": [{"price": p, "time": t} for p, t in hs[-5:]],
            "swing_lows": [{"price": p, "time": t} for p, t in ls[-5:]]}
