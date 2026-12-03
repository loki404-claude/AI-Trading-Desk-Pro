/* Shared helpers, toolbar, state. Every page waits for ATD_READY before using data. */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const TFS = ['1m', '5m', '15m', '30m', '1H', '4H', '1D', '1W'];
const STATUS = {realtime: ['LIVE', 'ok'], delayed: ['DELAYED', 'warn'], cached: ['CACHED', 'warn'], simulated: ['SIMULATED DEMO', 'demo'], unavailable: ['UNAVAILABLE', 'err']};
const badge = st => { const [t, c] = STATUS[st] || ['UNKNOWN', 'err']; return `<span class="badge b-${c}">${t}</span>`; };
const fmt = (p, d) => (p == null || isNaN(p)) ? '-' : Number(p).toLocaleString('en-US', {minimumFractionDigits: d ?? (Math.abs(p) >= 1000 ? 2 : Math.abs(p) >= 100 ? 3 : 5), maximumFractionDigits: d ?? (Math.abs(p) >= 1000 ? 2 : Math.abs(p) >= 100 ? 3 : 5)});
const pct = v => v == null ? '-' : (v > 0 ? '+' : '') + v.toFixed(2) + '%';
const cls = v => v > 0 ? 'up' : v < 0 ? 'down' : 'muted';
const utcStr = t => new Date(t * 1000).toISOString().replace('T', ' ').slice(0, 16) + ' UTC';
// AI answers are untrusted text: sanitise the Markdown, drop images/styles/forms (no tracking pixels), open links safely
if (window.DOMPurify) DOMPurify.addHook('afterSanitizeAttributes', n => { if (n.tagName === 'A') { n.setAttribute('target', '_blank'); n.setAttribute('rel', 'noopener noreferrer'); } });
const md = t => (window.marked && window.DOMPurify)
  ? DOMPurify.sanitize(marked.parse(t), {FORBID_TAGS: ['img', 'picture', 'source', 'svg', 'style', 'form', 'input', 'button', 'iframe'], FORBID_ATTR: ['style']})
  : esc(t).replace(/\n/g, '<br>');

async function api(path, opts = {}) {
  const o = {headers: {}, ...opts};
  if (o.body && !(o.body instanceof FormData)) { o.headers['Content-Type'] = 'application/json'; o.body = JSON.stringify(o.body); }
  let r, j;
  try { r = await fetch(path, o); } catch (e) { throw new Error('Cannot reach the server. Is the app still running?'); }
  try { j = await r.json(); } catch (e) { j = {error: 'Invalid server response'}; }
  if (!r.ok) { const e = new Error(j.error || r.statusText); e.data = j; throw e; }
  return j;
}

let SYMS = [];
const saved = JSON.parse(localStorage.getItem('atd_state') || '{}');
const state = {symbol: saved.symbol || ATD.defaultSymbol, tf: saved.tf || ATD.defaultTf, quote: null};
function setState(p) {
  Object.assign(state, p);
  localStorage.setItem('atd_state', JSON.stringify({symbol: state.symbol, tf: state.tf}));
  syncToolbar(); refreshQuote();
  document.dispatchEvent(new CustomEvent('atd:change'));
}
function setConn(ok, msg) { $('#conn').className = 'dot ' + (ok ? 'ok' : 'err'); $('#conn-t').textContent = ok ? 'connected' : (msg || 'no data'); }

function syncToolbar() {
  $('#sym').value = state.symbol;
  $$('#tfs button').forEach(b => b.classList.toggle('on', b.dataset.tf === state.tf));
}
async function refreshQuote() {
  try {
    const q = await api('/api/quote?symbol=' + encodeURIComponent(state.symbol));
    state.quote = q;
    if (q.error) { $('#t-price').textContent = '-'; $('#t-chg').textContent = ''; $('#t-badge').innerHTML = badge('unavailable'); setConn(false, q.error.slice(0, 40)); }
    else {
      $('#t-price').textContent = fmt(q.price);
      $('#t-chg').className = 'chg ' + cls(q.change_pct); $('#t-chg').textContent = pct(q.change_pct);
      $('#t-badge').innerHTML = badge(q.meta.status); setConn(true);
    }
  } catch (e) { setConn(false, 'server offline'); }
  document.dispatchEvent(new CustomEvent('atd:quote'));
}

const ATD_READY = (async () => {
  try { SYMS = await api('/api/symbols'); } catch (e) { SYMS = []; }
  const sel = $('#sym'), groups = {};
  SYMS.forEach(s => (groups[s.category] = groups[s.category] || []).push(s));
  sel.innerHTML = Object.entries(groups).map(([g, a]) => `<optgroup label="${g}">${a.map(s => `<option value="${esc(s.symbol)}">${esc(s.symbol)}${s.name !== s.symbol ? ' - ' + esc(s.name) : ''}</option>`).join('')}</optgroup>`).join('');
  if (!SYMS.find(s => s.symbol === state.symbol)) state.symbol = ATD.defaultSymbol;
  $('#tfs').innerHTML = TFS.map(t => `<button data-tf="${t}">${t}</button>`).join('');
  if (document.body.dataset.tf === '0') $('#tfs').style.display = 'none';
  sel.onchange = () => setState({symbol: sel.value});
  $('#tfs').onclick = e => { if (e.target.dataset.tf) setState({tf: e.target.dataset.tf}); };
  syncToolbar(); refreshQuote();
  setInterval(() => { $('#utc').textContent = new Date().toISOString().slice(11, 19) + ' UTC'; }, 1000);
  setInterval(() => { if (document.hidden) return; refreshQuote(); document.dispatchEvent(new CustomEvent('atd:tick')); }, Math.max(10, ATD.refresh) * 1000);
})();
