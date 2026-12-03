/* Candlestick chart (TradingView Lightweight Charts v4) with indicator + support/resistance overlays. */
const OVERLAYS = {ema20: ['#4c8dff', 'ema20'], ema50: ['#d4a84b', 'ema50'], ema200: ['#b36bff', 'ema200'], sma50: ['#9aa4b2', 'sma50'],
  bb: ['#5b6b80', ['bb_upper', 'bb_mid', 'bb_lower']]};
class PriceChart {
  constructor(el) {
    const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
    this.chart = LightweightCharts.createChart(el, {
      layout: {background: {color: 'transparent'}, textColor: css('--muted'), fontFamily: 'Segoe UI, sans-serif'},
      grid: {vertLines: {color: 'rgba(120,130,145,.08)'}, horzLines: {color: 'rgba(120,130,145,.08)'}},
      rightPriceScale: {borderColor: css('--border')}, timeScale: {borderColor: css('--border'), timeVisible: true, secondsVisible: false},
      crosshair: {mode: 0}, width: el.clientWidth, height: el.clientHeight});
    this.up = css('--up'); this.down = css('--down');
    this.candles = this.chart.addCandlestickSeries({upColor: this.up, downColor: this.down, borderVisible: false, wickUpColor: this.up, wickDownColor: this.down});
    this.vol = this.chart.addHistogramSeries({priceFormat: {type: 'volume'}, priceScaleId: ''});
    this.vol.priceScale().applyOptions({scaleMargins: {top: .82, bottom: 0}});
    this.lines = {}; this.pl = []; this.key = ''; this.last = null; this.byTime = {};
    new ResizeObserver(() => this.chart.applyOptions({width: el.clientWidth, height: el.clientHeight})).observe(el);
    this.chart.subscribeCrosshairMove(p => { const d = p.time ? this.byTime[p.time] : this.last; if (this.onHover && d) this.onHover(d); });
  }
  line(name, color) { return this.lines[name] || (this.lines[name] = this.chart.addLineSeries({color, lineWidth: 1, priceLineVisible: false, lastValueVisible: false})); }
  render(res, on) {
    const c = res.candles, key = res.symbol + res.tf;
    this.candles.setData(c.map(x => ({time: x.time, open: x.open, high: x.high, low: x.low, close: x.close})));
    const hasVol = c.some(x => x.volume > 0);
    this.vol.setData(hasVol ? c.map(x => ({time: x.time, value: x.volume, color: x.close >= x.open ? 'rgba(46,189,133,.35)' : 'rgba(246,70,93,.35)'})) : []);
    this.byTime = Object.fromEntries(c.map(x => [x.time, x])); this.last = c[c.length - 1];
    this.overlays(res, on);
    if (key !== this.key) { this.chart.timeScale().fitContent(); this.key = key; }
    if (this.onHover && this.last) this.onHover(this.last);
  }
  overlays(res, on) {
    const s = (res.indicators && res.indicators.series) || {};
    for (const [name, [color, ref]] of Object.entries(OVERLAYS)) {
      (Array.isArray(ref) ? ref : [ref]).forEach(r => { this.line(r, color).setData(on[name] && s[r] ? s[r] : []); });
    }
    this.pl.forEach(l => this.candles.removePriceLine(l)); this.pl = [];
    if (res.sr && on.sr) res.sr.zones.forEach(z => {
      const col = z.type === 'resistance' ? 'rgba(246,70,93,.75)' : 'rgba(46,189,133,.75)';
      this.pl.push(this.candles.createPriceLine({price: z.high, color: col, lineWidth: 1, lineStyle: 2, axisLabelVisible: false, title: (z.type === 'resistance' ? 'R' : 'S') + ' x' + z.touches}));
      this.pl.push(this.candles.createPriceLine({price: z.low, color: col, lineWidth: 1, lineStyle: 2, axisLabelVisible: false, title: ''}));
    });
    if (res.sr && on.kl) res.sr.key_levels.forEach(k => this.pl.push(this.candles.createPriceLine({price: k.price, color: 'rgba(212,168,75,.8)', lineWidth: 1, lineStyle: 3, axisLabelVisible: true, title: k.name.replace('Previous day', 'PD').replace(' (last 5 daily candles)', '')})));
  }
}
