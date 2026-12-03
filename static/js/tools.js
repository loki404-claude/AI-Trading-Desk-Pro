/* Risk calculator, journal, news, settings. */
const money = v => v == null ? '-' : Number(v).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const val = id => $('#' + id).value;

/* ----- risk ----- */
function initRisk() {
  const key = s => { const c = (SYMS.find(x => x.symbol === s) || {}).category; return c === 'Forex' ? (s.includes('JPY') ? 'Forex-JPY' : 'Forex') : c === 'Metals' ? (s === 'XAG/USD' ? 'Metals-XAG' : 'Metals-XAU') : c; };
  const fill = () => { const d = CONTRACTS[key($('#asset').value)] || {}; ['contract_size', 'tick_size', 'tick_value'].forEach(k => $('#' + k).value = d[k] ?? ''); $('#spec-note').textContent = d.note || ''; };
  $('#asset').innerHTML = SYMS.map(s => `<option>${esc(s.symbol)}</option>`).join(''); $('#asset').value = state.symbol; fill();
  $('#asset').onchange = fill; $('#max').textContent = ATD.maxRisk;
  $('#calc').onclick = async () => {
    const body = {direction: val('direction')}; ['balance', 'risk_pct', 'entry', 'stop_loss', 'take_profit', 'tick_size', 'tick_value', 'lot_step'].forEach(k => body[k] = val(k));
    const out = $('#res');
    try {
      const r = await api('/api/risk', {method: 'POST', body});
      out.innerHTML = `<div class="cards"><div class="panel"><h3>Amount at risk</h3><div class="big down">${money(r.risk_amount)}</div></div>
      <div class="panel"><h3>Position size (lots)</h3><div class="big">${r.lots}</div><div class="note">exact: ${r.lots_exact.toFixed(4)}</div></div>
      <div class="panel"><h3>SL distance</h3><div class="big">${fmt(r.sl_distance)}</div><div class="note">${r.sl_ticks.toFixed(1)} ticks</div></div>
      <div class="panel"><h3>Potential loss</h3><div class="big down">${money(r.potential_loss)}</div><div class="note">${r.actual_risk_pct.toFixed(2)}% of balance</div></div>
      <div class="panel"><h3>Potential gain</h3><div class="big up">${money(r.potential_gain)}</div></div>
      <div class="panel"><h3>Risk / reward</h3><div class="big">${r.rr == null ? '-' : '1 : ' + r.rr.toFixed(2)}</div></div></div>${r.warnings.map(w => `<div class="warnbox">${esc(w)}</div>`).join('')}`;
    } catch (e) { out.innerHTML = `<div class="errbox">${esc(e.message)}</div>`; }
  };
}

/* ----- journal ----- */
const J = {};
async function loadJournal() {
  const q = new URLSearchParams(); ['f-asset', 'f-result', 'f-month'].forEach(i => { if (val(i)) q.set(i.slice(2), val(i)); });
  const rows = await api('/api/journal?' + q), st = await api('/api/journal/stats');
  $('#trades').innerHTML = `<tr><th>Date</th><th>Asset</th><th>Dir</th><th class="r">Entry</th><th class="r">Exit</th><th class="r">SL</th><th class="r">TP</th><th>Setup</th><th>Result</th><th class="r">R</th><th></th></tr>` +
    (rows.map(t => `<tr><td>${t.trade_date}</td><td>${esc(t.asset)}</td><td>${t.direction}</td><td class="r mono">${fmt(t.entry)}</td><td class="r mono">${fmt(t.exit_price)}</td><td class="r mono">${fmt(t.stop_loss)}</td><td class="r mono">${fmt(t.take_profit)}</td>
    <td>${esc(t.setup || '')}${t.notes ? `<div class="note">${esc(t.notes)}</div>` : ''}${t.screenshot ? `<a href="/uploads/${t.screenshot}" target="_blank" rel="noopener">screenshot</a>` : ''}</td><td><span class="chip ${t.result === 'win' ? 'bullish' : t.result === 'loss' ? 'bearish' : ''}">${t.result}</span></td>
    <td class="r ${cls(t.r)}">${t.r == null ? '-' : t.r.toFixed(2)}</td><td><button data-del="${t.id}">x</button></td></tr>`).join('') || '<tr><td colspan=11 class="note">No trades yet.</td></tr>');
  $('#stats').innerHTML = `<div class="cards"><div class="panel"><h3>Closed trades</h3><div class="big">${st.closed}</div></div><div class="panel"><h3>Win rate</h3><div class="big">${st.win_rate ?? '-'}${st.win_rate != null ? '%' : ''}</div></div>
  <div class="panel"><h3>W / L</h3><div class="big">${st.wins} / ${st.losses}</div></div><div class="panel"><h3>Total R</h3><div class="big ${cls(st.total_r)}">${st.total_r}</div></div><div class="panel"><h3>Avg planned RR</h3><div class="big">${st.avg_planned_rr ?? '-'}</div></div></div>`;
  const tb = (a, h) => `<table><tr><th>${h}</th><th class="r">Trades</th><th class="r">Win %</th><th class="r">R</th></tr>${a.map(x => `<tr><td>${esc(x.k)}</td><td class="r">${x.trades}</td><td class="r">${x.win_rate}</td><td class="r ${cls(x.total_r)}">${x.total_r}</td></tr>`).join('') || '<tr><td colspan=4 class="note">No data</td></tr>'}</table>`;
  $('#by-month').innerHTML = tb(st.by_month, 'Month'); $('#by-setup').innerHTML = tb(st.by_setup, 'Setup');
  const c = st.curve;
  if (c.length < 2) { $('#curve').innerHTML = '<p class="note">Close at least 2 trades with exit and stop-loss to see the R-curve.</p>'; return; }
  const ys = c.map(p => p.cum_r), mn = Math.min(0, ...ys), mx = Math.max(0, ...ys) || 1, W = 600, H = 160, y = v => H - 10 - (v - mn) / ((mx - mn) || 1) * (H - 20);
  $('#curve').innerHTML = `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:170px"><line x1="0" x2="${W}" y1="${y(0)}" y2="${y(0)}" stroke="#7a8594" stroke-dasharray="4"/><polyline fill="none" stroke="#d4a84b" stroke-width="2" points="${c.map((p, i) => `${i / (c.length - 1) * W},${y(p.cum_r)}`).join(' ')}"/></svg><p class="note">Cumulative R (your journal data, not market data).</p>`;
}
function initJournal() {
  $('#asset').innerHTML = SYMS.map(s => `<option>${esc(s.symbol)}</option>`).join(''); $('#asset').value = state.symbol;
  $('#f-asset').innerHTML = '<option value="">All assets</option>' + SYMS.map(s => `<option>${esc(s.symbol)}</option>`).join('');
  $('#timeframe').innerHTML = TFS.map(t => `<option ${t === state.tf ? 'selected' : ''}>${t}</option>`).join('');
  $('#trade_date').value = new Date().toISOString().slice(0, 10);
  $('#jform').onsubmit = async e => {
    e.preventDefault(); $('#jerr').innerHTML = '';
    try { await api('/api/journal', {method: 'POST', body: new FormData($('#jform'))}); $('#jform').reset(); $('#trade_date').value = new Date().toISOString().slice(0, 10); loadJournal(); }
    catch (er) { $('#jerr').innerHTML = `<div class="errbox">${esc(er.message)}</div>`; }
  };
  $('#trades').onclick = async e => { if (e.target.dataset.del && confirm('Delete this trade?')) { await api('/api/journal/' + e.target.dataset.del, {method: 'DELETE'}); loadJournal(); } };
  ['f-asset', 'f-result', 'f-month'].forEach(i => $('#' + i).onchange = loadJournal);
  loadJournal();
}

/* ----- news ----- */
async function loadNews() {
  const scope = $('#scope').value, sym = scope === 'all' ? '' : state.symbol;
  $('#news').innerHTML = '<p class="note">Loading...</p>';
  try {
    const r = await api('/api/news?symbol=' + encodeURIComponent(sym));
    $('#news').innerHTML = (r.items.map(n => `<article><a href="${esc(n.url)}" target="_blank" rel="noopener noreferrer">${esc(n.headline)}</a><div class="note">${esc(n.source)} &middot; ${n.time ? utcStr(n.time) : ''}</div>${n.summary ? `<div>${esc(n.summary.slice(0, 220))}</div>` : ''}</article>`).join('')) || `<div class="warnbox">${esc(r.message)}</div>`;
  } catch (e) { $('#news').innerHTML = `<div class="errbox">${esc(e.message)}</div>`; }
}
function initNews() { $('#scope').onchange = loadNews; document.addEventListener('atd:change', () => $('#scope').value === 'asset' && loadNews()); loadNews(); }

/* ----- settings ----- */
async function initSettings() {
  const st = await api('/api/status'), yes = ok => `<span class="chip ${ok ? 'bullish' : 'bearish'}">${ok ? 'configured' : 'not configured'}</span>`;
  $('#status').innerHTML = `<table><tr><td>Market data mode: ${esc(st.market.requested)}<div class="note">Twelve Data key: ${st.market.td_key ? 'set' : 'not set'}${st.market.td_key ? ` &middot; used today ${st.market.td_used}/${st.market.td_limit} (then auto-switch to free sources)` : ''}</div></td><td class="r">${st.market.configured ? '<span class="chip bullish">live source</span>' : '<span class="chip">demo mode</span>'}</td></tr>` +
    (st.mt5 ? `<tr><td>MetaTrader 5<div class="note">${st.mt5.connected ? esc(st.mt5.server || '') + (st.mt5.demo ? ' (demo account)' : ' (LIVE account)') : esc(st.mt5.error || '')}</div></td><td class="r">${yes(st.mt5.connected)}</td></tr>` : '') + Object.entries(st.ai).map(([p, c]) => `<tr><td>AI: ${p}<div class="note">${c.models.map(esc).join(', ')}</div></td><td class="r">${yes(c.configured)}</td></tr>`).join('') +
    `<tr><td>News (${esc(st.news.provider)})</td><td class="r">${yes(st.news.configured)}</td></tr></table><p class="note">API keys live only in the .env file on your PC. Edit it, then restart run.bat.</p>`;
  const s = await api('/api/settings');
  $('#default_symbol').innerHTML = SYMS.map(x => `<option>${esc(x.symbol)}</option>`).join('');
  $('#default_tf').innerHTML = TFS.map(t => `<option>${t}</option>`).join('');
  ['default_symbol', 'default_tf', 'theme', 'refresh_seconds', 'favorites_only', 'max_risk_pct'].forEach(k => $('#' + k).value = s[k]);
  try { $('#fx_mode').value = localStorage.getItem('atd_fx') || 'lite'; } catch (e) { $('#fx_mode').value = 'lite'; }
  $('#save').onclick = async () => {
    const body = {}; ['default_symbol', 'default_tf', 'theme', 'refresh_seconds', 'favorites_only', 'max_risk_pct'].forEach(k => body[k] = val(k));
    try { localStorage.setItem('atd_fx', val('fx_mode')); } catch (e) {}   // animation mode lives in this browser only
    try { await api('/api/settings', {method: 'POST', body}); $('#saved').innerHTML = '<span class="up">Saved. Reloading...</span>'; setTimeout(() => location.reload(), 600); }
    catch (e) { $('#saved').innerHTML = `<span class="down">${esc(e.message)}</span>`; }
  };
}
ATD_READY.then(() => { const p = document.body.dataset.page; ({risk: initRisk, journal: initJournal, news: initNews, settings: initSettings})[p]?.(); });
