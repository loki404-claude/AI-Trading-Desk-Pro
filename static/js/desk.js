/* Dashboard + Charts + Market Analysis pages. Elements are optional so the same file serves all three. */
let DATA = null, chart = null, Q = {};
const wl = {filter: ATD.favoritesOnly ? 'Favorites' : 'All', sort: 'name', search: ''};
const ovState = () => Object.fromEntries($$('[data-ov]').map(i => [i.dataset.ov, i.checked]));

/* ---------- watchlist ---------- */
function renderWL() {
  const box = $('#wl-list'); if (!box) return;
  let rows = SYMS.filter(s => (wl.filter === 'All' || (wl.filter === 'Favorites' ? s.favorite : s.category === wl.filter)) && (s.symbol + s.name).toLowerCase().includes(wl.search));
  const ch = s => (Q[s.symbol] && Q[s.symbol].change_pct != null) ? Q[s.symbol].change_pct : -999;
  rows.sort(wl.sort === 'change' ? (a, b) => ch(b) - ch(a) : wl.sort === 'category' ? (a, b) => a.category.localeCompare(b.category) || a.symbol.localeCompare(b.symbol) : (a, b) => a.symbol.localeCompare(b.symbol));
  box.innerHTML = rows.map(s => { const q = Q[s.symbol] || {}, ok = q.price != null;
    return `<div class="wl-row ${s.symbol === state.symbol ? 'sel' : ''}" data-s="${esc(s.symbol)}"><button class="star ${s.favorite ? 'on' : ''}" data-fav="${esc(s.symbol)}" title="Favorite">&#9733;</button>
    <div>${esc(s.symbol)}<small>${esc(s.name !== s.symbol ? s.name : s.category)}</small></div><div class="p">${ok ? fmt(q.price) : '-'}</div><div class="c ${cls(q.change_pct)}">${ok ? pct(q.change_pct) : (q.pending ? '...' : '')}</div></div>`; }).join('') || '<div class="note">No assets match.</div>';
}
async function loadQuotes(refresh) { try { Q = await api('/api/quotes' + (refresh === true ? '?refresh=1' : '')); } catch (e) {} renderWL(); }
function initWL() {
  if (!$('#wl-list')) return;
  $('#wl-pills').innerHTML = ['All', 'Favorites', 'Forex', 'Metals', 'Crypto', 'Indices'].map(f => `<button data-f="${f}" class="${f === wl.filter ? 'on' : ''}">${f}</button>`).join('');
  $('#wl-pills').onclick = e => { if (e.target.dataset.f) { wl.filter = e.target.dataset.f; $$('#wl-pills button').forEach(b => b.classList.toggle('on', b.dataset.f === wl.filter)); renderWL(); } };
  $('#wl-search').oninput = e => { wl.search = e.target.value.toLowerCase(); renderWL(); };
  $('#wl-sort').onchange = e => { wl.sort = e.target.value; renderWL(); };
  $('#wl-list').onclick = async e => {
    const f = e.target.closest('[data-fav]');
    if (f) { e.stopPropagation(); const r = await api('/api/favorites', {method: 'POST', body: {symbol: f.dataset.fav}}); SYMS.find(s => s.symbol === f.dataset.fav).favorite = r.favorite; renderWL(); return; }
    const row = e.target.closest('[data-s]'); if (row) setState({symbol: row.dataset.s});
  };
  document.addEventListener('atd:change', renderWL);
  loadQuotes(); document.addEventListener('atd:tick', () => loadQuotes());
  $('#wl-refresh').onclick = async e => { e.target.disabled = true; e.target.textContent = 'Loading...'; await loadQuotes(true); e.target.disabled = false; e.target.textContent = 'Refresh prices'; };
}

/* ---------- sessions (DST-safe: uses IANA time zones via Intl) ---------- */
const SESS = [['Sydney', 'Australia/Sydney'], ['Tokyo', 'Asia/Tokyo'], ['London', 'Europe/London'], ['New York', 'America/New_York']];
function renderSessions() {
  const box = $('#sessions'); if (!box) return;
  const now = new Date(), info = SESS.map(([n, tz]) => {
    const p = Object.fromEntries(new Intl.DateTimeFormat('en-GB', {timeZone: tz, weekday: 'short', hour: '2-digit', minute: '2-digit', hourCycle: 'h23'}).formatToParts(now).map(x => [x.type, x.value]));
    const open = !['Sat', 'Sun'].includes(p.weekday) && +p.hour >= 8 && +p.hour < 17;
    return {n, open, t: `${p.hour}:${p.minute}`, day: p.weekday};
  });
  const ov = []; for (let i = 0; i < info.length; i++) for (let j = i + 1; j < info.length; j++) if (info[i].open && info[j].open) ov.push(info[i].n + ' / ' + info[j].n);
  box.innerHTML = '<div class="sess">' + info.map(s => `<div class="${s.open ? 'open' : ''}"><b>${s.n}</b> <span class="chip ${s.open ? 'bullish' : ''}">${s.open ? 'OPEN' : 'CLOSED'}</span><div class="mono muted">${s.day} ${s.t} local</div></div>`).join('') + '</div>' +
    `<p class="note">UTC ${now.toISOString().slice(11, 16)} &middot; Overlap: ${ov.join(', ') || 'none'}<br>Session = 08:00-17:00 local time, Mon-Fri (approximation).</p>`;
}
function marketStatus() {
  const cat = (SYMS.find(s => s.symbol === state.symbol) || {}).category, d = new Date(), day = d.getUTCDay(), h = d.getUTCHours();
  if (cat === 'Crypto') return 'Open 24/7';
  if (cat === 'Indices') return 'Hours vary by index (see exchange)';
  const closed = day === 6 || (day === 5 && h >= 22) || (day === 0 && h < 22);
  return closed ? 'Closed (weekend)' : 'Open (24h, Mon-Fri)';
}

/* ---------- chart + panels ---------- */
function showMsg(t) { const m = $('#chart-msg'); if (!m) return; m.classList.toggle('hide', !t); m.innerHTML = t || ''; }
function renderOHLC(c) {
  const el = $('#ohlc'); if (!el) return;
  const chg = c.close - c.open;
  el.innerHTML = `<span>O <b>${fmt(c.open)}</b></span><span>H <b>${fmt(c.high)}</b></span><span>L <b>${fmt(c.low)}</b></span><span>C <b class="${cls(chg)}">${fmt(c.close)}</b></span><span>Vol <b>${c.volume ? Math.round(c.volume).toLocaleString() : 'n/a'}</b></span>`;
}
function renderInfo() {
  const el = $('#info'); if (!el || !DATA) return;
  const q = state.quote || {}, m = DATA.meta;
  el.innerHTML = `<dl class="kv"><dt>Asset</dt><dd>${esc(state.symbol)}</dd><dt>Daily change</dt><dd class="${cls(q.change_pct)}">${pct(q.change_pct)}</dd>
  <dt>Daily high</dt><dd>${fmt(q.high)}</dd><dt>Daily low</dt><dd>${fmt(q.low)}</dd><dt>Prev. close</dt><dd>${fmt(q.prev_close)}</dd>
  <dt>Spread</dt><dd>${q.spread != null ? fmt(q.spread) : 'n/a (not provided)'}</dd><dt>Market status</dt><dd>${marketStatus()}</dd>
  <dt>Data provider</dt><dd>${esc(m.provider)}</dd><dt>Data type</dt><dd>${badge(m.status)}</dd>
  <dt>Last candle</dt><dd>${DATA.candles.length ? utcStr(DATA.candles[DATA.candles.length - 1].time) : '-'}</dd></dl>${m.note ? `<p class="note">${esc(m.note)}</p>` : ''}`;
}
function renderSnap() {
  const el = $('#snap'); if (!el || !DATA) return;
  const a = DATA.indicators; if (!a.ok) { el.innerHTML = `<p class="note">${esc(a.reason)}</p>`; return; }
  const S = a.states, L = a.latest;
  el.innerHTML = `<dl class="kv"><dt>Trend</dt><dd>${esc(a.summary.trend)}</dd><dt>Momentum</dt><dd>${esc(a.summary.momentum)}</dd><dt>Volatility</dt><dd>${esc(a.summary.volatility)}</dd>
  <dt>RSI (14)</dt><dd>${fmt(L.rsi, 1)} <span class="chip ${S.rsi}">${S.rsi}</span></dd><dt>MACD</dt><dd><span class="chip ${S.macd}">${S.macd}</span></dd></dl>`;
}
const chip = s => `<span class="chip ${s.split(' ')[0]}">${esc(s)}</span>`;
function renderAna() {
  const el = $('#ana'); if (!el || !DATA) return;
  const a = DATA.indicators, m = DATA.meta;
  $('#ana-meta').innerHTML = `${badge(m.status)} <span class="note">${esc(state.symbol)} &middot; ${state.tf} &middot; ${DATA.candles.length} candles &middot; ${DATA.candles.length ? 'last candle ' + utcStr(DATA.candles[DATA.candles.length - 1].time) : ''}</span>${m.note ? `<div class="warnbox">${esc(m.note)}</div>` : ''}`;
  if (!a.ok) { el.innerHTML = `<div class="warnbox">${esc(a.reason)}</div>`; $('#sr').innerHTML = ''; return; }
  const L = a.latest, S = a.states, r = (n, v, s) => `<tr><td>${n}</td><td class="r mono">${v}</td><td class="r">${chip(s)}</td></tr>`;
  const na = v => v == null ? 'n/a (needs more candles)' : fmt(v);
  $('#sum').innerHTML = [['Trend', a.summary.trend], ['Momentum', a.summary.momentum], ['Volatility', a.summary.volatility]].map(([k, v]) => `<div class="panel"><h3>${k}</h3><div style="margin-top:6px">${esc(v)}</div></div>`).join('');
  el.innerHTML = `<table><tr><th>Indicator</th><th class="r">Value</th><th class="r">State</th></tr>
  ${r('EMA 20', na(L.ema20), S.ema20)}${r('EMA 50', na(L.ema50), S.ema50)}${r('EMA 200', na(L.ema200), S.ema200)}${r('SMA 50', na(L.sma50), S.sma50)}
  ${r('RSI (14)', L.rsi == null ? 'n/a' : fmt(L.rsi, 1), S.rsi)}${r('MACD (12,26,9)', L.macd == null ? 'n/a' : `${fmt(L.macd)} / sig ${fmt(L.macd_signal)} / hist ${fmt(L.macd_hist)}`, S.macd)}
  ${r('ATR (14)', L.atr == null ? 'n/a' : `${fmt(L.atr)} (${L.atr_pct.toFixed(2)}%)`, S.atr)}${r('Bollinger (20,2)', L.bb_upper == null ? 'n/a' : `${fmt(L.bb_lower)} - ${fmt(L.bb_upper)} | %B ${(L.bb_pct_b * 100).toFixed(0)}%`, S.bb)}
  ${r('Volume', L.volume != null ? Math.round(L.volume).toLocaleString() + ' (avg20 ' + Math.round(L.volume_avg20).toLocaleString() + ')' : 'n/a', S.volume)}</table>`;
  const sr = DATA.sr;
  if (!sr) { $('#sr').innerHTML = ''; return; }
  const zr = z => `<tr><td class="${z.type === 'resistance' ? 'down' : 'up'}">${z.type}</td><td class="mono">${fmt(z.low)} - ${fmt(z.high)}</td><td>${z.timeframe}</td><td class="r">${z.touches}</td><td class="r">${z.strength}/100</td></tr>`;
  $('#sr').innerHTML = `<table><tr><th>Type</th><th>Zone</th><th>TF</th><th class="r">Touches</th><th class="r">Strength</th></tr>${sr.zones.map(zr).join('') || '<tr><td colspan=5 class="note">No zones found.</td></tr>'}</table>
  <h3 style="margin:14px 0 6px">Key levels</h3><table><tr><th>Level</th><th>Price</th><th>Type</th></tr>${sr.key_levels.map(k => `<tr><td>${esc(k.name)}</td><td class="mono">${fmt(k.price)}</td><td class="${k.type === 'resistance' ? 'down' : 'up'}">${k.type}</td></tr>`).join('') || '<tr><td colspan=3 class="note">Daily data unavailable.</td></tr>'}</table>
  <p class="note" style="margin-top:10px"><b>Method:</b> ${esc(sr.method)}</p>`;
}
function renderHero() {
  const el = $('#hero'); if (!el) return;
  const q = state.quote || {}, s = SYMS.find(x => x.symbol === state.symbol) || {}, lo = q.low, hi = q.high;
  const pos = (lo != null && hi != null && hi > lo && q.price != null) ? Math.min(100, Math.max(0, (q.price - lo) / (hi - lo) * 100)) : 50;
  el.innerHTML = `<div><div class="h-name">${esc(state.symbol)}</div><div class="st"><span class="note">${esc(s.name || '')}</span>${q.meta ? badge(q.meta.status) : ''}</div></div>
  <div class="h-price ${cls(q.change_pct)}">${q.price != null ? fmt(q.price) : '-'}<small>${pct(q.change_pct)}</small></div>
  <div><div class="note">Today's range</div><div class="rbar"><i style="left:${pos}%"></i></div><div class="rl mono"><span>${fmt(lo)}</span><span>${fmt(hi)}</span></div></div>`;
}
async function loadAnalysis() {
  if (!$('#chart') && !$('#ana') && !$('#snap')) return;
  showMsg('Loading ' + esc(state.symbol) + '...');
  try {
    DATA = await api(`/api/analysis?symbol=${encodeURIComponent(state.symbol)}&tf=${state.tf}`);
    if (window.NOCHART) showMsg('<div><b>Chart library could not load.</b><br>Check your internet connection and refresh. Prices and analysis below still work.</div>');
    else if (!DATA.candles.length) { showMsg(`<div><b>No data</b><br>${esc(DATA.meta.note)}</div>`); setConn(false, 'no data'); }
    else { showMsg(''); setConn(true); }
    if (window.NOCHART) setConn(true);
    if (chart && DATA.candles.length) chart.render(DATA, ovState());
    $('#chart-badge') && ($('#chart-badge').innerHTML = badge(DATA.meta.status));
    renderInfo(); renderSnap(); renderAna();
  } catch (e) { showMsg(`<div><b>Error</b><br>${esc(e.message)}</div>`); setConn(false, 'error'); }
}

ATD_READY.then(() => {
  if ($('#chart')) {
    try {
      chart = new PriceChart($('#chart')); chart.onHover = renderOHLC;
      $$('[data-ov]').forEach(i => i.onchange = () => DATA && DATA.candles.length && chart.overlays(DATA, ovState()));
    } catch (e) { chart = null; window.NOCHART = true; }  // chart library blocked/offline: rest of the page still works
  }
  initWL(); renderSessions(); setInterval(renderSessions, 30000);
  loadAnalysis();
  document.addEventListener('atd:change', loadAnalysis);
  document.addEventListener('atd:tick', loadAnalysis);
  document.addEventListener('atd:quote', () => { renderInfo(); renderHero(); }); renderHero();
});
