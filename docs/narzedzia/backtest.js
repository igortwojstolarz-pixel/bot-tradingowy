/* Backtest patternów (swing). Użycie:
 *   node backtest.js synthetic [ziarno] [liczba_świec]   – dane losowe (test silnika, "sufit szczęścia")
 *   node backtest.js plik.csv godziny_interwału          – dane z giełdy (t_ms,o,h,l,c,v)
 * Zasady: sygnał na zamknięciu świecy, wejście na otwarciu następnej, SL liczony pierwszy gdy SL i TP
 * w tej samej świecy, opłata 0,1% pozycji (wejście+wyjście), jedna pozycja naraz. */
'use strict';
const fs = require('fs');
const P = require('../patterns.js');

const FEE = 0.001, MAXBARS = 60;

function mulberry32(a) { return function () { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
function gauss(r) { let u = 0, v = 0; while (u === 0) u = r(); while (v === 0) v = r(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }

function synthetic(n, seed, sig, tfMs) {
  const r = mulberry32(seed), c = [], t0 = Date.UTC(2022, 0, 1);
  let p = 20000;
  for (let i = 0; i < n; i++) {
    const o = p, cl = o * Math.exp(sig * gauss(r));
    const h = Math.max(o, cl) + Math.abs(gauss(r)) * sig * 0.5 * o, l = Math.min(o, cl) - Math.abs(gauss(r)) * sig * 0.5 * o;
    c.push({ t: t0 + i * tfMs, o, h, l, c: cl, v: 1000 * (1 + Math.abs(gauss(r))) });
    p = cl;
  }
  return c;
}

function loadCsv(path) {
  const c = [];
  for (const line of fs.readFileSync(path, 'utf8').split('\n')) {
    const x = line.trim().split(',').map(Number);
    if (x.length >= 5 && x.every(v => v === v)) c.push({ t: x[0], o: x[1], h: x[2], l: x[3], c: x[4], v: x[5] || 0 });
  }
  return c;
}

// jedna transakcja na sygnał; zwraca listę transakcji (jedna pozycja naraz)
function run(c, A, sigs, cfg) {
  const trades = []; let busy = -1;
  for (const s of sigs) {
    if (s.i <= busy) continue;
    let e = s.i + 1, loRef = s.lo, hiRef = s.hi;
    if (cfg.confirm) {                       // potwierdzenie: następna świeca zamyka się poza zakresem świecy sygnału
      const j = s.i + 1; if (j + 1 >= c.length) break;
      const ok = s.dir === 'long' ? c[j].c > s.hi : c[j].c < s.lo;
      if (!ok) continue;
      loRef = Math.min(loRef, c[j].l); hiRef = Math.max(hiRef, c[j].h); e = j + 1;
    }
    if (e >= c.length) break;
    const long = s.dir === 'long', entry = c[e].o, a = A[s.i];
    let dist;
    if (cfg.stop === 'struct') dist = long ? entry - (loRef - 0.5 * a) : (hiRef + 0.5 * a) - entry;
    else dist = cfg.stop * a;
    if (!(dist >= 0.5 * a) || dist > 6 * a) continue;
    const sl = long ? entry - dist : entry + dist, tp = long ? entry + cfg.rr * dist : entry - cfg.rr * dist;
    let exit = null, xi = e;
    for (let j = e; j < c.length && j <= e + MAXBARS; j++) {
      const b = c[j]; xi = j;
      if (long ? b.l <= sl : b.h >= sl) { exit = sl; break; }
      if (long ? b.h >= tp : b.l <= tp) { exit = tp; break; }
      if (j === e + MAXBARS || j === c.length - 1) { exit = b.c; break; }
    }
    const gross = (long ? exit - entry : entry - exit) / dist, net = gross - FEE * entry / dist;
    trades.push({ t: c[e].t, gross, net, feeR: FEE * entry / dist, distPct: dist / entry });
    busy = xi;
  }
  return trades;
}

function stats(tr, t0, t1) {
  const n = tr.length; if (!n) return { n: 0 };
  const sum = (a, f) => a.reduce((x, y) => x + f(y), 0);
  const oosT = t0 + (t1 - t0) * 2 / 3, oos = tr.filter(x => x.t >= oosT);
  let posQ = 0, usedQ = 0;
  for (let q = 0; q < 4; q++) {
    const part = tr.filter(x => x.t >= t0 + (t1 - t0) * q / 4 && x.t < t0 + (t1 - t0) * (q + 1) / 4 + 1);
    if (part.length >= 3) { usedQ++; if (sum(part, x => x.net) > 0) posQ++; }
  }
  const mu = sum(tr, x => x.net) / n, sd = Math.sqrt(sum(tr, x => (x.net - mu) ** 2) / Math.max(1, n - 1));
  return { n, t: sd > 0 ? mu / (sd / Math.sqrt(n)) : 0, win: tr.filter(x => x.net > 0).length / n, avgNet: sum(tr, x => x.net) / n, avgGross: sum(tr, x => x.gross) / n,
    sumNet: sum(tr, x => x.net), avgFee: sum(tr, x => x.feeR) / n, avgDist: sum(tr, x => x.distPct) / n,
    oosN: oos.length, oosAvg: oos.length ? sum(oos, x => x.net) / oos.length : NaN, posQ, usedQ };
}

const FILTERS = {
  all: () => true,
  zone: s => s.atZone,
  trend: (s, b) => s.dir === 'long' ? b[s.i] > 0 : b[s.i] < 0,
  zone_trend: (s, b) => s.atZone && (s.dir === 'long' ? b[s.i] > 0 : b[s.i] < 0),
  zone_trend_vol: (s, b) => s.atZone && s.volx >= 1.5 && (s.dir === 'long' ? b[s.i] > 0 : b[s.i] < 0)
};
const group = t => (t === 'doublebottom' || t === 'doubletop') ? 'double' : t;

function evaluate(c, tfHours, opts) {
  opts = opts || {};
  const det = P.detect(c), A = det.atr, bias = P.htfBias(c, Math.round(24 / tfHours), 50);
  const t0 = c[0].t, t1 = c[c.length - 1].t, rows = [];
  const groups = [...new Set(det.signals.map(s => group(s.type)))];
  const counts = {}; for (const s of det.signals) counts[group(s.type)] = (counts[group(s.type)] || 0) + 1;
  for (const g of groups) {
    const base = det.signals.filter(s => group(s.type) === g);
    for (const [fname, f] of Object.entries(FILTERS)) {
      const sigs = base.filter(s => f(s, bias));
      for (const stop of [1.5, 2.5, 3.5, 'struct']) for (const rr of [1.5, 2, 3, 4]) for (const confirm of [false, true]) {
        const st = stats(run(c, A, sigs, { stop, rr, confirm }), t0, t1);
        if (st.n) rows.push(Object.assign({ g, f: fname, stop, rr, confirm }, st));
      }
    }
  }
  return { rows, counts, nBars: c.length, nSig: det.signals.length };
}

function fmt(r) {
  const p = x => (x * 100).toFixed(0) + '%';
  return `${r.g.padEnd(12)} ${r.f.padEnd(15)} stop=${String(r.stop).padEnd(6)} rr=${r.rr} ${r.confirm ? 'conf  ' : 'noconf'} n=${String(r.n).padEnd(4)} win=${p(r.win).padEnd(4)} net=${r.avgNet.toFixed(3).padStart(7)} brutto=${r.avgGross.toFixed(3).padStart(7)} oos(n=${r.oosN})=${isNaN(r.oosAvg) ? '  -  ' : r.oosAvg.toFixed(3)} kw+=${r.posQ}/${r.usedQ}`;
}

function report(res, title) {
  const ok = res.rows.filter(r => r.n >= 30);
  const mean = (a, f) => a.reduce((x, y) => x + f(y), 0) / (a.length || 1);
  console.log(`== ${title}: świec ${res.nBars}, sygnałów ${res.nSig}, kombinacji z n>=30: ${ok.length}`);
  console.log('sygnały wg patternu:', JSON.stringify(res.counts));
  console.log(`średnio po wszystkich kombinacjach: net=${mean(ok, r => r.avgNet).toFixed(3)}R brutto=${mean(ok, r => r.avgGross).toFixed(3)}R opłata=${mean(ok, r => r.avgFee).toFixed(3)}R śr.stop=${(mean(ok, r => r.avgDist) * 100).toFixed(1)}%`);
  console.log('-- TOP 8 wg śr. R netto (n>=30):');
  for (const r of ok.slice().sort((a, b) => b.avgNet - a.avgNet).slice(0, 8)) console.log(fmt(r));
  console.log('-- najlepsza kombinacja dla każdego patternu:');
  for (const g of Object.keys(res.counts)) {
    const x = ok.filter(r => r.g === g).sort((a, b) => b.avgNet - a.avgNet)[0];
    if (x) console.log(fmt(x)); else console.log(g + ': za mało transakcji');
  }
}

// Baseline: wejścia bez żadnego patternu (co świecę, gdy nie ma pozycji): w kierunku trendu HTF albo losowo.
function baseline(c, bias, mode, seed) {
  const r = mulberry32(seed || 5), out = [];
  for (let i = 60; i < c.length - 2; i++) {
    const dir = mode === 'random' ? (r() < 0.5 ? 'long' : 'short') : bias[i] > 0 ? 'long' : bias[i] < 0 ? 'short' : null;
    if (dir) out.push({ i, t: c[i].t, dir, lo: c[i].l, hi: c[i].h, atZone: true, volx: 1, type: 'base' });
  }
  return out;
}

// Raport "bez wybierania najlepszych": stałe ustawienia (stop 2,5 ATR, cel 2R i 3R, bez potwierdzenia),
// każdy pattern w czterech filtrach + baseline (sam trend / losowo) + młot osobno long / short.
function focus(c, tfHours) {
  const det = P.detect(c), A = det.atr, bias = P.htfBias(c, Math.round(24 / tfHours), 50);
  const t0 = c[0].t, t1 = c[c.length - 1].t, line = [];
  const cell = (sigs, rr, stop) => { const s = stats(run(c, A, sigs, { stop: stop || 2.5, rr, confirm: false }), t0, t1); return s.n ? `${String(s.n).padStart(4)} ${s.avgNet.toFixed(2).padStart(5)} t=${s.t.toFixed(1).padStart(4)}` : '   -'; };
  const hdr = rr => `rr=${rr}: ` + ['all', 'zone', 'trend', 'zone_trend'].map(x => x.padStart(18)).join(' ');
  console.log(`== FOCUS (stop 2,5 ATR, bez potwierdzenia) – komórka: n, śr.R netto, t`);
  for (const rr of [2, 3]) {
    console.log('\n' + hdr(rr));
    for (const g of ['sweep', 'rejection', 'bos', 'choch', 'engulf', 'hammer', 'fakey', 'double']) {
      const base = det.signals.filter(s => group(s.type) === g);
      console.log(g.padEnd(12) + ['all', 'zone', 'trend', 'zone_trend'].map(f => cell(base.filter(s => FILTERS[f](s, bias)), rr).padStart(18)).join(' '));
    }
    const tb = baseline(c, bias, 'trend'), rb = baseline(c, bias, 'random');
    console.log('BASE trend  ' + cell(tb, rr).padStart(18) + '   (wejścia bez patternu, kierunek trendu HTF)');
    console.log('BASE losowo ' + cell(rb, rr).padStart(18) + '   (wejścia bez patternu, losowy kierunek)');
  }
  console.log('\nMłot osobno (rr=2 | rr=3), stop 2,5 ATR:');
  const h = det.signals.filter(s => s.type === 'hammer');
  for (const [nm, f] of [['long, wszędzie', s => s.dir === 'long'], ['short, wszędzie', s => s.dir === 'short'],
    ['long, przy strefie', s => s.dir === 'long' && s.atZone], ['short, przy strefie', s => s.dir === 'short' && s.atZone],
    ['long, z trendem', s => s.dir === 'long' && FILTERS.trend(s, bias)], ['short, z trendem', s => s.dir === 'short' && FILTERS.trend(s, bias)]])
    console.log(nm.padEnd(22) + cell(h.filter(f), 2).padStart(18) + ' |' + cell(h.filter(f), 3).padStart(18));
}

module.exports = { synthetic, loadCsv, run, stats, evaluate, report, focus, baseline, FILTERS };

if (require.main === module) {
  const [a, b, d] = process.argv.slice(2);
  if (a === 'synthetic') {
    const seed = +b || 1, n = +d || 6000;
    const c = synthetic(n, seed, 0.012, 4 * 3600e3);
    if (process.argv[5] === 'focus') focus(c, 4); else report(evaluate(c, 4), `DANE LOSOWE (ziarno ${seed}, H4)`);
  } else if (a) {
    if (d === 'focus') focus(loadCsv(a), +b || 4); else report(evaluate(loadCsv(a), +b || 4), a);
  } else console.log('Użycie: node backtest.js synthetic [ziarno] [świec] [focus] | node backtest.js plik.csv godziny [focus]');
}
