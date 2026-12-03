/* AI Analyst + AI Chat pages. API keys never reach the browser: the server calls the AI provider. */
async function loadModels() {
  const sel = $('#model'); let ms = [];
  try { ms = await api('/api/ai/models'); } catch (e) {}
  const ok = ms.filter(m => m.configured);
  sel.innerHTML = ok.length ? ok.map(m => `<option value="${esc(m.id)}">${esc(m.label)}</option>`).join('') : '<option value="">No AI key configured</option>';
  if (!ok.length) $('#ai-warn').innerHTML = '<div class="warnbox">No AI key found. Open the <b>.env</b> file, add GEMINI_API_KEY or GROQ_API_KEY, then restart run.bat.</div>';
  const last = localStorage.getItem('atd_model'); if (last && ok.find(m => m.id === last)) sel.value = last;
  sel.onchange = () => localStorage.setItem('atd_model', sel.value);
}
const ctxLine = () => `<span class="note">Context: <b>${esc(state.symbol)}</b> &middot; <b>${state.tf}</b> (change from the top bar)</span>`;

/* ----- analyst ----- */
async function runAnalysis() {
  const btn = $('#go'), out = $('#out'); btn.disabled = true;
  out.innerHTML = '<div class="typing"><span></span><span></span><span></span> Analysing real chart data...</div>';
  try {
    const r = await api('/api/ai/analyze', {method: 'POST', body: {symbol: state.symbol, tf: state.tf, model: $('#model').value, lang: $('#lang').value}});
    const c = r.context;
    out.innerHTML = `<div class="note" style="margin-bottom:8px">${badge(c.data_status)} Model: ${esc(r.model)} &middot; Data: ${esc(c.data_provider)} &middot; last candle ${esc(c.last_candle_time)} &middot; generated ${esc(c.now_utc)}</div><div class="md">${md(r.text)}</div>
    <details style="margin-top:14px"><summary class="note">Data sent to the AI (transparency)</summary><pre class="mono note" style="white-space:pre-wrap">${esc(JSON.stringify(c, null, 1))}</pre></details>
    <p class="note">AI output is educational analysis, can be wrong and is not financial advice.</p>`;
  } catch (e) { out.innerHTML = `<div class="errbox">${esc(e.message)}</div>`; }
  btn.disabled = false;
}

/* ----- chat ----- */
function addBubble(role, html) { const d = document.createElement('div'); d.className = 'bub ' + role; d.innerHTML = html; const l = $('#log'); l.appendChild(d); l.scrollTop = l.scrollHeight; return d; }
async function send(text) {
  text = (text || '').trim(); if (!text) return;
  addBubble('user', esc(text)); $('#msg').value = '';
  const t = addBubble('assistant', '<div class="typing"><span></span><span></span><span></span></div>'); $('#send').disabled = true;
  try {
    const r = await api('/api/ai/chat', {method: 'POST', body: {message: text, symbol: state.symbol, tf: state.tf, model: $('#model').value}});
    t.innerHTML = `<div class="md">${md(r.text)}</div><div class="note">${esc(r.model)}</div>`;
  } catch (e) { t.innerHTML = `<div class="errbox">${esc(e.message)}</div>`; }
  $('#send').disabled = false; $('#log').scrollTop = 1e9;
}
async function initChat() {
  try { (await api('/api/ai/history')).forEach(m => addBubble(m.role, m.role === 'user' ? esc(m.content) : `<div class="md">${md(m.content)}</div>`)); } catch (e) {}
  if (!$('#log').children.length) addBubble('assistant', '<div class="md">Ask me about the selected asset or any trading concept. I only use real data supplied by the app, never invent prices. Hindi and English both work.</div>');
  $('#send').onclick = () => send($('#msg').value);
  $('#msg').onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send($('#msg').value); } };
  $('#clear').onclick = async () => { await api('/api/ai/history', {method: 'DELETE'}); $('#log').innerHTML = ''; };
  $$('[data-q]').forEach(b => b.onclick = () => send(b.dataset.q.replace('{s}', state.symbol)));
}
ATD_READY.then(async () => {
  await loadModels();
  const ctx = $('#ctx'); const up = () => ctx.innerHTML = ctxLine(); up(); document.addEventListener('atd:change', up);
  if ($('#go')) $('#go').onclick = runAnalysis;
  if ($('#log')) initChat();
});
