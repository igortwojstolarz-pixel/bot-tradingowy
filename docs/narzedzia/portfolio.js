/* Portfel trendowy: kanał Donchiana (N świec) z trailing stopem 3 ATR, wiele par naraz, wielkość pozycji z ryzyka,
 * wycena co świecę (MTM), opłaty i funding, porównanie z kup-i-trzymaj (BTC oraz równo ważony koszyk par).
 * node portfolio.js [wyniki.txt]
 * Założenia (podane w nagłówku wyniku): ryzyko na transakcję R% kapitału liczone od początkowego stopu 3 ATR,
 * łączna ekspozycja ≤ G × kapitał, opłata 0,12% pozycji w obie strony, funding: longi płacą 0,01% / 8 h, shorty nie zarabiają. */
'use strict';
const fs = require('fs');
const B = require('./backtest.js');
const P = require(fs.existsSync(__dirname + '/patterns.js') ? './patterns.js' : '../patterns.js');
const PAIRS = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT', 'BNBUSDT', 'AVAXUSDT'];
const HOURS = { '4H': 4, '12H': 12, '1D': 24 };
const T0 = Date.UTC(2021, 0, 1);
const DAY = 864e5;

// transakcje jednej pary: wejście na otwarciu następnej świecy po wybiciu, wyjście na otwarciu po sygnale wyjścia
function trades(c, N, trail) {
  const A = P.atr(c, 14), M = Math.max(2, Math.round(N / 2)), out = [];
  let pos = null;
  for (let i = Math.max(N, 20); i < c.length - 1; i++) {
    let hiN = -Infinity, loN = Infinity, hiM = -Infinity, loM = Infinity;
    for (let j = i - N; j < i; j++) { if (c[j].h > hiN) hiN = c[j].h; if (c[j].l < loN) loN = c[j].l; }
    for (let j = i - M; j < i; j++) { if (c[j].h > hiM) hiM = c[j].h; if (c[j].l < loM) loM = c[j].l; }
    const b = c[i];
    if (pos) {
      pos.ext = pos.long ? Math.max(pos.ext, b.c) : Math.min(pos.ext, b.c);
      const stopHit = pos.long ? b.c < pos.ext - trail * pos.atr : b.c > pos.ext + trail * pos.atr;
      const chanExit = pos.long ? b.c < loM : b.c > hiM;
      if (stopHit || chanExit) { pos.i1 = i + 1; pos.exit = c[i + 1].o; out.push(pos); pos = null; }
    }
    if (!pos && A[i] > 0) {
      if (b.c > hiN) pos = { long: true, i0: i + 1, entry: c[i + 1].o, ext: b.c, atr: A[i] };
      else if (b.c < loN) pos = { long: false, i0: i + 1, entry: c[i + 1].o, ext: b.c, atr: A[i] };
    }
  }
  if (pos) { pos.i1 = c.length - 1; pos.exit = c[c.length - 1].c; out.push(pos); }
  return out;
}

function loadAll(tf, only) {
  const d = {};
  for (const s of (only || PAIRS)) { const f = `data/${s}_${tf}.csv`; if (fs.existsSync(f)) d[s] = B.loadCsv(f); }
  return d;
}

// symulacja portfela. opts: {risk, G, feeRT, fund8h, mode: 'LS'|'L'|'S', invert}
function simulate(data, tf, N, opts) {
  const o = Object.assign({ risk: 0.01, G: 2, feeRT: 0.0012, fund8h: 0.0001, mode: 'LS', invert: false, trail: 3, t0: T0, t1: Infinity }, opts);
  const barH = HOURS[tf], syms = Object.keys(data);
  const idx = {}, ev = {}; // idx[s]: mapa t -> i ; ev[t]: {exits:[], entries:[]}
  const times = new Set();
  for (const s of syms) {
    const c = data[s]; idx[s] = new Map(c.map((b, i) => [b.t, i]));
    for (const b of c) if (b.t >= o.t0 && b.t <= o.t1) times.add(b.t);
    for (const tr of trades(c, N, o.trail)) {
      let long = tr.long; if (o.invert) long = !long;
      if (o.mode === 'L' && !long) continue; if (o.mode === 'S' && long) continue;
      const te = c[tr.i0].t, tx = c[tr.i1].t; if (te < o.t0 || tx > o.t1) continue;
      (ev[te] = ev[te] || { exits: [], entries: [] }).entries.push({ s, long, entry: tr.entry, exit: tr.exit, atr: tr.atr, tx });
      (ev[tx] = ev[tx] || { exits: [], entries: [] });
    }
  }
  const grid = [...times].sort((a, b) => a - b);
  let cash = 1, open = [];
  const last = {}; // ostatnia znana cena zamknięcia pary
  const eqSeries = [];
  const price = (s, t, field) => { const i = idx[s].get(t); return i === undefined ? last[s] : data[s][i][field]; };
  const unreal = (t, field) => open.reduce((a, p) => a + p.notional * (p.dir) * (price(p.s, t, field) / p.entry - 1), 0);
  for (const t of grid) {
    const e = ev[t];
    // wyjścia na otwarciu
    if (e) for (const p of open.filter(p => p.tx === t)) {
      const x = p.exitPrice; cash += p.notional * p.dir * (x / p.entry - 1) - p.notional * o.feeRT / 2;
    }
    open = open.filter(p => p.tx > t);
    // wejścia na otwarciu
    if (e) for (const en of e.entries) {
      const E = cash + unreal(t, 'o');
      const stopPct = o.trail * en.atr / en.entry;
      let notional = E * o.risk / stopPct;
      const gross = open.reduce((a, p) => a + p.notional, 0);
      notional = Math.min(notional, E * o.G - gross);
      if (notional < E * 0.005) continue;
      cash -= notional * o.feeRT / 2;
      open.push({ s: en.s, dir: en.long ? 1 : -1, entry: en.entry, notional, tx: en.tx, exitPrice: en.exit });
    }
    // koniec świecy: wycena po close, funding
    for (const s of syms) { const i = idx[s].get(t); if (i !== undefined) last[s] = data[s][i].c; }
    for (const p of open) cash -= p.notional * o.fund8h * (barH / 8) * (p.dir > 0 ? 1 : 0);
    eqSeries.push([t, cash + unreal(t, 'c')]);
  }
  return eqSeries;
}

function dailyize(series) { // ostatnia wartość z każdej doby UTC
  const m = new Map(); for (const [t, v] of series) m.set(Math.floor(t / DAY), v);
  return [...m.entries()].sort((a, b) => a[0] - b[0]);
}
function metrics(daily) {
  const v = daily.map(x => x[1]), n = v.length, years = n / 365;
  const rets = []; for (let i = 1; i < n; i++) rets.push(v[i] / v[i - 1] - 1);
  const mean = rets.reduce((a, b) => a + b, 0) / rets.length, sd = Math.sqrt(rets.reduce((a, b) => a + (b - mean) ** 2, 0) / (rets.length - 1));
  let peak = -Infinity, dd = 0; for (const x of v) { peak = Math.max(peak, x); dd = Math.min(dd, x / peak - 1); }
  const cagr = Math.pow(v[n - 1] / v[0], 1 / years) - 1;
  const byYear = {}; // zwrot w roku kalendarzowym
  let prevY = null, startV = v[0];
  for (let i = 0; i < n; i++) { const y = new Date(daily[i][0] * DAY).getUTCFullYear(); if (prevY !== null && y !== prevY) { byYear[prevY] = v[i - 1] / startV - 1; startV = v[i - 1]; } prevY = y; }
  byYear[prevY] = v[n - 1] / startV - 1;
  return { cagr, vol: sd * Math.sqrt(365), sharpe: mean / sd * Math.sqrt(365), dd, calmar: cagr / Math.abs(dd), end: v[n - 1], byYear };
}
// kup-i-trzymaj: BTC oraz koszyk równo ważony (codzienne równe wagi dostępnych par), na siatce dobowej D1
function benchmarks(t0 = T0, t1 = Infinity, only) {
  const d1 = loadAll('1D'), maps = {}; if (only) for (const s of Object.keys(d1)) if (!only.includes(s)) delete d1[s]; let days = new Set();
  for (const s in d1) { maps[s] = new Map(d1[s].map(b => [Math.floor(b.t / DAY), b.c])); for (const b of d1[s]) if (b.t >= t0 && b.t <= t1) days.add(Math.floor(b.t / DAY)); }
  days = [...days].sort((a, b) => a - b);
  let btc = 1, ew = 1; const sb = [], se = [];
  for (let k = 0; k < days.length; k++) {
    if (k > 0) {
      const d = days[k], p = days[k - 1]; let sum = 0, cnt = 0;
      for (const s in maps) { const a = maps[s].get(p), b = maps[s].get(d); if (a && b) { sum += b / a - 1; cnt++; } }
      if (cnt) ew *= 1 + sum / cnt;
      btc *= maps.BTCUSDT.get(d) / maps.BTCUSDT.get(p);
    }
    sb.push([days[k], btc]); se.push([days[k], ew]);
  }
  return { btc: metrics(sb), ew: metrics(se) };
}

const pct = (x, w = 5) => (x * 100).toFixed(0).padStart(w) + '%';
function row(name, m) {
  const ys = Object.keys(m.byYear).sort().map(y => `${y.slice(2)}:${(m.byYear[y] * 100).toFixed(0)}%`).join(' ');
  return `${name.padEnd(24)} CAGR ${pct(m.cagr)} zmienność ${pct(m.vol)} Sharpe ${m.sharpe.toFixed(2).padStart(5)} maks.DD ${pct(m.dd)} Calmar ${m.calmar.toFixed(2).padStart(5)} | lata ${ys}`;
}

function main(outFile) {
  const lines = []; const log = x => { lines.push(x); console.log(x); };
  const bm = benchmarks();
  log('PORTFEL TRENDOWY (Donchian N, trailing 3 ATR) – od 2021-01-01, kapitał 1, wycena co świecę');
  log('założenia: ryzyko 1% kapitału na transakcję od stopu 3 ATR, ekspozycja łączna ≤ 2× kapitał, opłata 0,12% w obie strony, funding longów 0,01%/8h (shorty nie zarabiają), do 9 par');
  log('\n--- Kup-i-trzymaj (bez opłat) ---');
  log(row('BTC kup-i-trzymaj', bm.btc)); log(row('koszyk 9 par (równe wagi)', bm.ew));
  const results = {};
  for (const tf of ['4H', '12H', '1D']) {
    const data = loadAll(tf);
    log(`\n--- ${tf} (${Object.keys(data).length} par) ---`);
    for (const N of [20, 55, 100]) for (const [mode, inv] of [['LS', false], ['L', false], ['S', false], ['LS', true]]) {
      const m = metrics(dailyize(simulate(data, tf, N, { mode, invert: inv })));
      results[`${tf}|${N}|${mode}${inv ? 'inv' : ''}`] = m;
      log(row(`${tf} N=${N} ${inv ? 'ODWRÓCONY' : mode === 'LS' ? 'long+short' : mode === 'L' ? 'tylko long' : 'tylko short'}`, m));
    }
  }
  log('\n--- Wrażliwość (long+short, N=55): ryzyko, opłata, funding, limit ekspozycji ---');
  for (const tf of ['4H', '12H', '1D']) {
    const data = loadAll(tf);
    for (const [name, op] of [['ryzyko 0,5%', { risk: 0.005 }], ['ryzyko 2%', { risk: 0.02 }], ['G=1 (bez dźwigni)', { G: 1 }], ['G=3', { G: 3 }], ['opłata 0,2%', { feeRT: 0.002 }], ['bez funding', { fund8h: 0 }], ['funding 0,03%/8h', { fund8h: 0.0003 }]])
      log(row(`${tf} N=55 ${name}`, metrics(dailyize(simulate(data, tf, 55, op)))));
  }
  if (outFile) fs.writeFileSync(outFile, lines.join('\n') + '\n');
}
module.exports = { trades, simulate, metrics, dailyize, benchmarks, loadAll, row, T0 };
if (require.main === module) main(process.argv[2]);
