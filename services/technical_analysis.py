"""Indicators calculated from real candle data (pure Python, no pandas needed).
If there are not enough candles the value is None - nothing is invented."""


def sma(vals, n):
    out = [None] * len(vals)
    for i in range(n - 1, len(vals)):
        out[i] = sum(vals[i - n + 1:i + 1]) / n
    return out


def ema(vals, n):
    out = [None] * len(vals)
    if len(vals) < n:
        return out
    k, e = 2 / (n + 1), sum(vals[:n]) / n
    out[n - 1] = e
    for i in range(n, len(vals)):
        e = vals[i] * k + e * (1 - k)
        out[i] = e
    return out


def rsi(vals, n=14):
    out = [None] * len(vals)
    if len(vals) <= n:
        return out
    gains = [max(vals[i] - vals[i - 1], 0) for i in range(1, len(vals))]
    losses = [max(vals[i - 1] - vals[i], 0) for i in range(1, len(vals))]
    ag, al = sum(gains[:n]) / n, sum(losses[:n]) / n
    for i in range(n, len(vals)):
        if i > n:
            ag = (ag * (n - 1) + gains[i - 1]) / n
            al = (al * (n - 1) + losses[i - 1]) / n
        out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def macd(vals, fast=12, slow=26, sig=9):
    ef, es = ema(vals, fast), ema(vals, slow)
    line = [a - b if a is not None and b is not None else None for a, b in zip(ef, es)]
    valid = [x for x in line if x is not None]
    sg = ema(valid, sig)
    signal = [None] * (len(line) - len(valid)) + sg
    hist = [a - b if a is not None and b is not None else None for a, b in zip(line, signal)]
    return line, signal, hist


def atr(candles, n=14):
    out = [None] * len(candles)
    if len(candles) <= n:
        return out
    tr = [candles[0]["high"] - candles[0]["low"]]
    for i in range(1, len(candles)):
        c, p = candles[i], candles[i - 1]["close"]
        tr.append(max(c["high"] - c["low"], abs(c["high"] - p), abs(c["low"] - p)))
    a = sum(tr[1:n + 1]) / n
    out[n] = a
    for i in range(n + 1, len(candles)):
        a = (a * (n - 1) + tr[i]) / n
        out[i] = a
    return out


def bollinger(vals, n=20, k=2):
    mid, up, lo = sma(vals, n), [None] * len(vals), [None] * len(vals)
    for i in range(n - 1, len(vals)):
        w = vals[i - n + 1:i + 1]
        sd = (sum((x - mid[i]) ** 2 for x in w) / n) ** 0.5
        up[i], lo[i] = mid[i] + k * sd, mid[i] - k * sd
    return up, mid, lo


def _series(candles, vals, dec=6):
    return [{"time": c["time"], "value": round(v, dec)} for c, v in zip(candles, vals) if v is not None]


def _last(a):
    return a[-1] if a and a[-1] is not None else None


def analyze(candles):
    """Return indicator series (for chart overlays), latest values, states and summaries."""
    if len(candles) < 30:
        return {"ok": False, "reason": f"Only {len(candles)} candles available; at least 30 are needed."}
    closes = [c["close"] for c in candles]
    e20, e50, e200, s50 = ema(closes, 20), ema(closes, 50), ema(closes, 200), sma(closes, 50)
    r, (m, sg, h), a = rsi(closes), macd(closes), atr(candles)
    bu, bm, bl = bollinger(closes)
    price = closes[-1]
    vols = [c.get("volume") or 0 for c in candles]
    has_vol = sum(1 for v in vols if v) > len(vols) * 0.5

    L = {"price": price, "ema20": _last(e20), "ema50": _last(e50), "ema200": _last(e200), "sma50": _last(s50),
         "rsi": _last(r), "macd": _last(m), "macd_signal": _last(sg), "macd_hist": _last(h), "atr": _last(a),
         "bb_upper": _last(bu), "bb_mid": _last(bm), "bb_lower": _last(bl)}
    L["atr_pct"] = L["atr"] / price * 100 if L["atr"] else None
    S = {}
    for k in ("ema20", "ema50", "ema200", "sma50"):
        S[k] = "n/a" if L[k] is None else "bullish" if price > L[k] else "bearish"
    rv = L["rsi"]
    S["rsi"] = "n/a" if rv is None else "overbought" if rv >= 70 else "oversold" if rv <= 30 else \
        "bullish" if rv >= 55 else "bearish" if rv <= 45 else "neutral"
    if L["macd"] is None or L["macd_hist"] is None:
        S["macd"] = "n/a"
    else:
        S["macd"] = "bullish" if L["macd"] > L["macd_signal"] and L["macd_hist"] > 0 else \
            "bearish" if L["macd"] < L["macd_signal"] and L["macd_hist"] < 0 else "neutral"
    recent = [x for x in a[-50:] if x is not None]
    if L["atr"] and len(recent) >= 20:
        ratio = L["atr"] / (sum(recent) / len(recent))
        S["atr"] = "high volatility" if ratio > 1.25 else "low volatility" if ratio < 0.8 else "normal volatility"
        L["atr_ratio"] = ratio
    else:
        S["atr"] = "n/a"
    if L["bb_upper"] is not None:
        width = L["bb_upper"] - L["bb_lower"]
        L["bb_pct_b"] = (price - L["bb_lower"]) / width if width else None
        L["bb_width_pct"] = width / L["bb_mid"] * 100
        S["bb"] = "overbought zone" if price >= L["bb_upper"] else "oversold zone" if price <= L["bb_lower"] else \
            "bullish" if price > L["bb_mid"] else "bearish"
    else:
        S["bb"] = "n/a"
    if has_vol:
        avg = sum(vols[-21:-1]) / 20
        L["volume"], L["volume_avg20"] = vols[-1], avg
        S["volume"] = "above average" if vols[-1] > avg * 1.3 else "below average" if vols[-1] < avg * 0.7 else "average"
    else:
        S["volume"] = "n/a (provider sends no volume for this symbol)"

    # --- summaries
    votes = [S[k] for k in ("ema20", "ema50", "ema200") if S[k] != "n/a"]
    bulls, bears = votes.count("bullish"), votes.count("bearish")
    if L["ema20"] and L["ema50"] and L["ema200"] and price > L["ema20"] > L["ema50"] > L["ema200"]:
        trend = "Strong uptrend (price > EMA20 > EMA50 > EMA200)"
    elif L["ema20"] and L["ema50"] and L["ema200"] and price < L["ema20"] < L["ema50"] < L["ema200"]:
        trend = "Strong downtrend (price < EMA20 < EMA50 < EMA200)"
    elif not votes:
        trend = "Unknown (not enough data)"
    else:
        trend = "Mildly bullish" if bulls > bears else "Mildly bearish" if bears > bulls else "Mixed / ranging"
    mom = [S[k] for k in ("rsi", "macd") if S[k] in ("bullish", "bearish", "overbought", "oversold")]
    momentum = "Unknown" if not mom else "Bullish momentum" if mom.count("bullish") > mom.count("bearish") + mom.count("overbought") \
        else "Bearish momentum" if mom.count("bearish") > mom.count("bullish") + mom.count("oversold") else "Mixed / stretched"
    vol_txt = S["atr"].capitalize() + (f" (ATR {L['atr_pct']:.2f}% of price)" if L["atr_pct"] else "")
    return {"ok": True, "latest": L, "states": S, "summary": {"trend": trend, "momentum": momentum, "volatility": vol_txt},
            "series": {"ema20": _series(candles, e20), "ema50": _series(candles, e50), "ema200": _series(candles, e200),
                       "sma50": _series(candles, s50), "bb_upper": _series(candles, bu), "bb_mid": _series(candles, bm),
                       "bb_lower": _series(candles, bl)}}
