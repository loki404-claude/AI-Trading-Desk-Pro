# AI Trading Desk Pro

Apne PC pe chalne wala AI trading analysis desk. Browser me khulta hai, alag app install nahi karni. Isme live chart, indicators, support/resistance, AI analyst, AI chat, risk calculator, trading journal aur news sab ek jagah hai.

![Dashboard](docs/dashboard.png)

> **Dhyan rahe:** ye sirf padhai aur analysis ke liye hai. Ye koi trade nahi lagata, financial advice bhi nahi hai, aur AI galat bhi ho sakta hai. Trading me paisa doob sakta hai.

## Kya-kya hai

- **Dashboard:** bada price, candlestick chart, watchlist (search, favorite, sort), market sessions
- **Charts:** EMA 20/50/200, SMA, Bollinger, support/resistance lines, previous day high/low aur pivots
- **Market Analysis:** EMA, RSI, MACD, ATR, Bollinger ki values aur trend/momentum ka summary
- **AI Analyst:** selected asset ka AI analysis, sirf asli data ke basis pe (price khud se nahi banata)
- **AI Chat:** Hindi ya English me sawal pucho, jaise "Explain RSI"
- **Risk Calculator:** kitna lot lena hai, risk kitna hai, risk/reward kya hai
- **Trading Journal:** apne trades likho, win rate aur R-curve dekho, screenshot lagao
- **News:** headlines (iske liye news key chahiye)

Data pe hamesha badge lagta hai: `LIVE`, `DELAYED`, `CACHED`, `SIMULATED DEMO` ya `UNAVAILABLE`. Nakli demo data kabhi asli bata ke nahi dikhaya jata.

![AI analysis](docs/analysis.png)

## Chalane ka tareeka

### Windows (step by step)

1. **Python install karo:** https://www.python.org/downloads/ se Python 3.12 (64-bit). Install screen pe sabse pehle **"Add python.exe to PATH"** tick karo, phir Install Now.
2. **Project lo:** GitHub pe **Code > Download ZIP**, phir zip pe right-click karke **Extract All**. Zip ke andar se mat chalana.
3. **`run.bat` pe double-click karo.** Pehli baar packages install hote hain, thoda time lagta hai. Phir browser me `http://127.0.0.1:5000` khud khul jata hai.
4. Jo **black window** khuli rahti hai wahi server hai, use band mat karna. Band karna ho to us window me `CTRL + C` dabao.

Agle baar bas `run.bat` chalao, install dobara nahi hota.

Is waqt data **SIMULATED DEMO** (nakli) hoga. Asli data aur AI ke liye neeche wali keys daalo, phir black window band karke `run.bat` dobara chalao.

### Mac / Linux

Python 3.9 ya naya chahiye (3.11/3.12 best).

```
sh run.sh
```

Bina kisi key ke bhi app khul jati hai. Asli data aur AI ke liye neeche wali keys daalo.

## `.env` me keys daalna

Pehli baar chalane pe `.env` file `.env.example` se khud ban jati hai. Use Notepad me kholo, har line `NAAM=value` hoti hai. `=` ke baad space ya quotes mat lagana. Save karke app dobara chalao.

**AI (koi ek key bhi chalegi):**

| Setting | Kahan se lein |
|---|---|
| `GEMINI_API_KEY` | https://aistudio.google.com/apikey |
| `GROQ_API_KEY` | https://console.groq.com/keys |
| `GEMINI_MODEL_1..3`, `GROQ_MODEL_1..3` | model ke naam. "model not found" aaye to docs se naya naam daalo |

Ek model fail ho jaye (limit khatam) to app baaki models khud try karti hai.

**Market data (`MARKET_DATA_PROVIDER`):**

| Value | Matlab |
|---|---|
| `auto` | Crypto Binance se, baaki Twelve Data (key ho to) warna Yahoo se |
| `mt5` | Tumhare MetaTrader 5 se live price (Windows). Sabse achha |
| `twelvedata` | Sirf Twelve Data, `MARKET_DATA_API_KEY` chahiye |
| `yahoo` | Sirf Yahoo (unofficial, kabhi delayed) |
| `binance` | Sirf crypto |
| `demo` | Nakli data, sirf test ke liye |

Twelve Data ki free limit kam hai, isliye app din me `MARKET_DATA_DAILY_LIMIT` (default 700) tak hi use karti hai, phir free sources pe chali jati hai.

**MetaTrader 5 (optional):** app sirf price padhti hai, trade nahi karti. MT5 install karke demo account login rakho, `.env` me `MARKET_DATA_PROVIDER=mt5` likho, aur `pip install -r requirements-mt5.txt` chalao (Windows + 64-bit Python 3.9 se 3.12). Zyada options `.env.example` me comment ke saath likhe hain.

**News (optional):** `NEWS_PROVIDER=finnhub` aur `NEWS_API_KEY=` (https://finnhub.io/register). Key na ho to News page pe saaf message aata hai, nakli headlines nahi.

## Animation aur CPU

Background animation **Settings > Animation** se badal sakte ho: `Light` (default), `Full` ya `Off`. Laptop slow lage to `Off` kar do. Window background me ho to animation khud dheemi ho jati hai.

## Galti aaye to

| Problem | Hal |
|---|---|
| `Python not found` | Python install karo, "Add to PATH" tick karo |
| Sab kuch SIMULATED DEMO | `.env` me `MARKET_DATA_PROVIDER=auto` karo aur restart |
| `UNAVAILABLE` | Chart ke upar note me wajah likhi hoti hai (limit, symbol, internet) |
| Binance block hai | App `data-api.binance.vision` khud try karti hai. Phir bhi na chale to `yahoo` use karo |
| AI: "No AI key configured" | `.env` me `GEMINI_API_KEY` ya `GROQ_API_KEY` daalo |
| AI: rate limit / quota | Free limit khatam. Thodi der baad ya dropdown se doosra model |
| Port busy | `.env` me `PORT=5001` |
| MT5: `IPC initialize failed` | MT5 install karo aur login rakho, `MT5_PATH` me `terminal64.exe` ka path daalo |
| Indices (US30, NAS100) nahi aate | Kuch providers me paid hote hain. `config.py` ke `SYMBOLS` me symbol badal sakte ho |

Yahoo ke gold/silver ke prices futures ke hote hain, spot se thode alag.

## Privacy

App sirf `127.0.0.1` pe chalti hai, yaani bas tumhare PC pe. Journal aur chat `instance/` folder me rehte hain jo GitHub pe nahi jata. API keys sirf `.env` me hain. AI ko jo data bheja gaya wo "Data sent to the AI" me dikhta hai. Charts ki libraries `static/vendor/` me saath me hain, isliye chart ke liye CDN nahi chahiye.

## Developers ke liye

```
pip install -r requirements-dev.txt
python -m pytest
```

```
app.py             Flask ki shuruaat
config.py          settings aur asset list (SYMBOLS)
services/          market_data, technical_analysis, support_resistance, ai_service, news_service, risk_calculator
routes/            pages aur API
database/          SQLite (journal, settings, watchlist, chat)
templates/ static/ HTML, css, js, vendor libraries
tests/             pytest tests
```

## Credits

Flask, [TradingView Lightweight Charts](https://tradingview.github.io/lightweight-charts/), marked, DOMPurify. Data: MetaTrader 5, Binance public API, Yahoo Finance (unofficial), Twelve Data. AI: Google Gemini, Groq. Libraries ke licenses `static/vendor/licenses/` me hain.

## License

MIT, details `LICENSE` file me.
