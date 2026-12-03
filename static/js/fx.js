/* Cinematic layer: 3D neon floor with flying candles (canvas), cursor glare, card tilt, price flash.
   Built to be light on the CPU: frame-rate cap, cached glow layers, no work while the tab is hidden and a
   slow-down when the window is not focused. Mode is chosen in Settings > Background animation and saved
   in localStorage ("atd_fx"): lite (default) | full | off. */
(() => {
  const rm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let mode = 'lite'; try { mode = localStorage.getItem('atd_fx') || 'lite'; } catch (e) {}
  if (!['lite', 'full', 'off'].includes(mode)) mode = 'lite';
  document.documentElement.dataset.fx = mode;          // CSS drops the (very expensive) glass blur in lite/off
  const still = rm || mode === 'off';                 // still = draw one frame, never animate
  const FPS = mode === 'full' ? 30 : 20, SCALE = mode === 'full' ? .75 : .5, SHADOWS = mode === 'full';   // soft background: drawing it at 50-75% size is invisible but much cheaper
  const cv = document.getElementById('fx'), g = cv.getContext('2d');
  let W, H, dpr, mx = 0, my = 0, tx = 0, ty = 0, last = 0, scroll = 0, raf = 0, bg = null, vg = null;
  const layer = draw => { const c = document.createElement('canvas'); c.width = W; c.height = H; draw(c.getContext('2d')); return c; };
  const glow = (x, px, py, r, c) => { const k = x.createRadialGradient(px, py, 0, px, py, r); k.addColorStop(0, c); k.addColorStop(1, 'transparent'); x.fillStyle = k; x.fillRect(0, 0, W, H); };
  const build = () => {      // glows, floor tint and vignette never change: draw them once, then just blit
    const hy0 = H * .46;
    bg = layer(x => {
      glow(x, W * .18, H * .22, W * .5, 'rgba(124,92,255,.26)'); glow(x, W * .88, H * .12, W * .42, 'rgba(34,211,238,.15)'); glow(x, W / 2, hy0, W * .38, 'rgba(255,77,125,.12)');
      const fl = x.createLinearGradient(0, hy0, 0, H); fl.addColorStop(0, 'rgba(90,70,220,.05)'); fl.addColorStop(1, 'rgba(20,10,70,.55)'); x.fillStyle = fl; x.fillRect(0, hy0, W, H - hy0);
    });
    vg = layer(x => { const v = x.createRadialGradient(W / 2, H / 2, H * .3, W / 2, H / 2, H * .95); v.addColorStop(0, 'transparent'); v.addColorStop(1, 'rgba(3,3,12,.65)'); x.fillStyle = v; x.fillRect(0, 0, W, H); });
  };
  const size = () => { dpr = SCALE; W = cv.width = Math.round(innerWidth * dpr); H = cv.height = Math.round(innerHeight * dpr); build(); if (still) draw(0); };
  let rz = 0; addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(size, 150); });
  addEventListener('mousemove', e => { tx = e.clientX / innerWidth - .5; ty = e.clientY / innerHeight - .5; }, {passive: true});
  const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim() || '#3df5b0';
  const rgb = c => { const n = parseInt(c.replace('#', ''), 16); return [n >> 16, n >> 8 & 255, n & 255]; };
  const CAM = 2.2, NEAR = 3, FAR = 42, SPEED = 1.6;
  const mk = z => ({x: (Math.random() - .5) * 34, z, h: Math.random() * 3 + .7, w: .42, up: Math.random() > .45});
  const bars = Array.from({length: mode === 'full' ? 34 : 22}, () => mk(NEAR + Math.random() * (FAR - NEAR)));
  let colors = null; const palette = () => colors || (colors = [rgb(css('--up')), rgb(css('--down'))]);

  function draw(dt) {
    scroll += SPEED * dt;
    mx += (tx - mx) * .04; my += (ty - my) * .04;
    const cx = W / 2 - mx * W * .07, hy = H * .46 + my * H * .05, f = W * .55;
    const X = (x, z) => cx + (x / z) * f, Y = z => hy + (CAM / z) * f;
    g.clearRect(0, 0, W, H);
    g.drawImage(bg, 0, 0);
    g.lineWidth = Math.max(.75, dpr);
    g.strokeStyle = 'rgba(140,125,255,.13)'; g.beginPath();   // lines running to the vanishing point (one path, one stroke)
    for (let i = -24; i <= 24; i++) { g.moveTo(X(i * 2, 60), Y(60)); g.lineTo(X(i * 2, 2.6), Y(2.6)); }
    g.stroke();
    for (let z = 2.6 + (2.5 - scroll % 2.5); z < 60; z += 2.5) {  // lines sliding toward you
      g.strokeStyle = `rgba(150,130,255,${.04 + .3 * Math.pow(1 - z / 60, 2.2)})`; g.beginPath(); g.moveTo(0, Y(z)); g.lineTo(W, Y(z)); g.stroke();
    }
    g.strokeStyle = 'rgba(120,210,255,.35)'; g.beginPath(); g.moveTo(0, hy); g.lineTo(W, hy); g.stroke();
    const [up, dn] = palette();
    bars.sort((a, b) => b.z - a.z);
    for (const b of bars) {
      if (!still) b.z -= SPEED * dt;
      if (b.z < NEAR) Object.assign(b, mk(FAR + Math.random() * 6));
      const bw = b.w / b.z * f, x0 = X(b.x, b.z) - bw / 2, yb = Y(b.z), yt = hy + (CAM - b.h) / b.z * f, d = bw * .38;
      if (x0 > W + 200 || x0 < -200) continue;
      const a = Math.max(0, Math.min(1, (FAR - b.z) / 16)) * .9, c = b.up ? up : dn;
      if (SHADOWS) { g.shadowColor = `rgb(${c})`; g.shadowBlur = 7 * dpr * a; }   // glow is the most expensive part: full mode only
      g.strokeStyle = `rgba(${c},${a})`; g.beginPath(); g.moveTo(x0 + bw / 2, yt - (yb - yt) * .18); g.lineTo(x0 + bw / 2, yb + (yb - yt) * .06); g.stroke();  // wick
      const by = yt + (yb - yt) * .12, bh = (yb - yt) * .68;
      g.fillStyle = `rgba(${c},${a * .55})`; g.fillRect(x0, by, bw, bh);                                  // front face
      g.fillStyle = `rgba(${c},${a * .3})`; g.beginPath(); g.moveTo(x0 + bw, by); g.lineTo(x0 + bw + d, by - d * .6); g.lineTo(x0 + bw + d, by + bh - d * .6); g.lineTo(x0 + bw, by + bh); g.fill();  // side
      g.fillStyle = `rgba(255,255,255,${a * .28})`; g.beginPath(); g.moveTo(x0, by); g.lineTo(x0 + bw, by); g.lineTo(x0 + bw + d, by - d * .6); g.lineTo(x0 + d, by - d * .6); g.fill();  // top
      if (SHADOWS) g.shadowBlur = 0;
    }
    g.drawImage(vg, 0, 0);
  }

  function frame(t) {
    raf = 0;
    if (document.hidden) return;                       // nothing to draw: loop stops, visibilitychange restarts it
    const fps = document.hasFocus() ? FPS : 4;         // window visible but you are working elsewhere: slow down
    const since = t - last;
    if (since >= 1000 / fps - 2) { last = t; draw(Math.min(.12, since / 1000)); }
    kick();
  }
  const kick = () => { if (!raf && !still && !document.hidden) raf = requestAnimationFrame(frame); };   // guard: never two loops
  size();
  if (!still) kick();
  document.addEventListener('visibilitychange', () => { last = performance.now(); kick(); });

  /* cursor glare on every panel, 3D tilt on the small cards only (never on chart/forms) */
  const TILT = '.cards .panel, .g3 > .panel';
  document.addEventListener('mousemove', e => {
    const p = e.target.closest && e.target.closest('.panel'); if (!p) return;
    const r = p.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    p.style.setProperty('--mx', x + 'px'); p.style.setProperty('--my', y + 'px');
    if (!rm && p.matches(TILT)) { p.style.setProperty('--ry', ((x / r.width - .5) * 8) + 'deg'); p.style.setProperty('--rx', (-(y / r.height - .5) * 8) + 'deg'); }
  });
  document.addEventListener('mouseout', e => {
    const p = e.target.closest && e.target.closest(TILT);
    if (p && !p.contains(e.relatedTarget)) { p.style.setProperty('--rx', '0deg'); p.style.setProperty('--ry', '0deg'); }
  });
  /* one-time intro: panels present at load rise out of the dark */
  if (!rm) document.querySelectorAll('.content .panel').forEach((p, i) => { p.style.setProperty('--i', Math.min(i, 12)); p.classList.add('rise'); });
  /* price flash: glows green/red when the price ticks */
  const px = document.getElementById('t-price'); let prev = null;
  new MutationObserver(() => {
    const v = parseFloat(px.textContent.replace(/,/g, '')); if (isNaN(v)) return;
    if (prev !== null && v !== prev) { px.classList.remove('f-up', 'f-dn'); void px.offsetWidth; px.classList.add(v > prev ? 'f-up' : 'f-dn'); }
    prev = v;
  }).observe(px, {childList: true, characterData: true, subtree: true});
  document.addEventListener('atd:change', () => { prev = null; });
})();
