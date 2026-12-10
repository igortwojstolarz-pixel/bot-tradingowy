/* Bateria testów zdarzeń w OBIE strony. Dla każdego zdarzenia (np. RSI < 20, skok wolumenu, ruch > 2 ATR) liczymy zwrot od otwarcia
 * następnej świecy do otwarcia po h świecach, w kierunku "po zdarzeniu" d; ujemne t = odwrócenie działa.
 * Zwrot korygowany o dryf pary (średni zwrot h-świecowy całej pary), t liczone na średnich z kubełków czasu (korelacja między parami),
 * zdarzenia rozrzedzone (min. h+1 świec odstępu na parę). Próg po poprawce Bonferroniego dla ~144 testów: |t| ≥ 3,6.
 * node events.js [wyniki.txt] */
'use strict';
const fs = require('fs');
const B = require('./backtest.js');
const P = require(fs.existsSync(__dirname + '/patterns.js') ? './patterns.js' : '../patterns.js');
const FEE = 0.001;
const TFS = ['15m', '30m', '1H', '4H', '12H', '1D'];
const TFMS = { '15m': 9e5, '30m': 18e5, '1H': 36e5, '4H': 144e5, '12H': 432e5, '1D': 864e5 };
const HZ = [1, 4, 12, 24];
const DISC = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT'];
const CONF = { '15m': ['XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT'], '30m': ['XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT'], '1H': ['XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT'],
  '4H': ['XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT', 'BNBUSDT', 'AVAXUSDT'], '12H': ['XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT', 'BNBUSDT', 'AVAXUSDT'], '1D': ['XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT', 'BNBUSDT', 'AVAXUSDT'] };

function rsi(c, n) {
  const out = new Float64Array(c.length).fill(50); let ag = 0, al = 0;
  for (let i = 1; i < c.length; i++) {
    const ch = c[i].c - c[i - 1].c, g = Math.max(ch, 0), l = Math.max(-ch, 0);
    if (i <= n) { ag += g / n; al += l / n; } else { ag = (ag * (n - 1) + g) / n; al = (al * (n - 1) + l) / n; }
    if (i >= n) out[i] = al === 0 ? 100 : 100 - 100 / (1 + ag / al);
  }
  return out;
}
function bands(c, n, k) {
  const lo = new Float64Array(c.length).fill(NaN), hi = new Float64Array(c.length).fill(NaN);
  for (let i = n - 1; i < c.length; i++) { let s = 0, q = 0; for (let j = i - n + 1; j <= i; j++) { s += c[j].c; q += c[j].c * c[j].c; } const m = s / n, sd = Math.sqrt(Math.max(0, q / n - m * m)); lo[i] = m - k * sd; hi[i] = m + k * sd; }
  return { lo, hi };
}
const EVENTS = {
  ruch2ATR: c => { const A = P.atr(c, 14); return i => (A[i] > 0 && Math.abs(c[i].c - c[i].o) >= 2 * A[i]) ? Math.sign(c[i].c - c[i].o) : 0; },
  wol3x: c => { const A = P.atr(c, 14); return i => { if (i < 21 || !(A[i] > 0)) return 0; let s = 0; for (let j = i - 20; j < i; j++) s += c[j].v; return (c[i].v >= 3 * s / 20 && Math.abs(c[i].c - c[i].o) >= 0.5 * A[i]) ? Math.sign(c[i].c - c[i].o) : 0; }; },
  RSI14_20_80: c => { const R = rsi(c, 14); return i => (i < 20) ? 0 : (R[i] < 20 && R[i - 1] >= 20) ? 1 : (R[i] > 80 && R[i - 1] <= 80) ? -1 : 0; },
  Boll20_2: c => { const b = bands(c, 20, 2); return i => (i < 21) ? 0 : (c[i].c < b.lo[i] && c[i - 1].c >= b.lo[i - 1]) ? 1 : (c[i].c > b.hi[i] && c[i - 1].c <= b.hi[i - 1]) ? -1 : 0; },
  seria4: c => i => { if (i < 5) return 0; let up = 0, dn = 0; for (let j = i - 3; j <= i; j++) { if (c[j].c > c[j - 1].c) up++; else if (c[j].c < c[j - 1].c) dn++; } return up === 4 && !(c[i - 4].c > c[i - 5].c && 0) ? -1 : dn === 4 ? 1 : 0; },
  wybicie20: c => i => { if (i < 21) return 0; let hh = -Infinity, ll = Infinity; for (let j = i - 20; j < i; j++) { hh = Math.max(hh, c[j].h); ll = Math.min(ll, c[j].l); } return c[i].c > hh ? 1 : c[i].c < ll ? -1 : 0; },
};

function collect(c, sig, h, tfMs) { // zdarzenia rozrzedzone: [{x: surowy d*r, d, r, t}] oraz dryf pary
  const n = c.length, ev = []; let last = -1e9, sum = 0, cnt = 0;
  for (let i = 0; i + 1 + h < n; i += h) { sum += c[i + 1 + h].o / c[i + 1].o - 1; cnt++; }
  const mu = cnt ? sum / cnt : 0;
  for (let i = 25; i + 1 + h < n; i++) {
    const d = sig(i); if (!d || i - last < h + 1) continue; last = i;
    const r = c[i + 1 + h].o / c[i + 1].o - 1;
    ev.push({ d, r, adj: d * (r - mu), raw: d * r, t: c[i + 1].t });
  }
  return ev;
}
function stat(ev, h, tfMs) { // t po kubełkach czasu
  if (ev.length < 12) return null;
  const bucket = Math.max(h * tfMs, 216e5), m = new Map();
  for (const e of ev) { const k = Math.floor(e.t / bucket); const a = m.get(k) || [0, 0, 0]; a[0] += e.adj; a[1] += e.raw; a[2]++; m.set(k, a); }
  const cl = [...m.values()].map(a => a[0] / a[2]);
  const mean = cl.reduce((a, b) => a + b, 0) / cl.length, sd = Math.sqrt(cl.reduce((a, b) => a + (b - mean) ** 2, 0) / Math.max(1, cl.length - 1));
  const adjMean = ev.reduce((a, e) => a + e.adj, 0) / ev.length, rawMean = ev.reduce((a, e) => a + e.raw, 0) / ev.length;
  return { n: ev.length, clusters: cl.length, adj: adjMean, net: rawMean - FEE, t: sd > 0 ? mean / (sd / Math.sqrt(cl.length)) : 0 };
}
function main(outFile) {
  const lines = []; const log = x => { lines.push(x); console.log(x); };
  const all = [];
  for (const tf of TFS) {
    const load = list => list.map(s => ({ s, f: `data/${s}_${tf}.csv` })).filter(x => fs.existsSync(x.f)).map(x => ({ s: x.s, c: B.loadCsv(x.f) }));
    const disc = load(DISC), conf = load(CONF[tf]);
    for (const name of Object.keys(EVENTS)) {
      const sigs = {}; for (const p of disc.concat(conf)) sigs[p.s] = EVENTS[name](p.c);
      for (const h of HZ) {
        const evD = [].concat(...disc.map(p => collect(p.c, sigs[p.s], h, TFMS[tf]))), evC = [].concat(...conf.map(p => collect(p.c, sigs[p.s], h, TFMS[tf])));
        const sd = stat(evD, h, TFMS[tf]), sc = stat(evC, h, TFMS[tf]); if (!sd) continue;
        evD.sort((a, b) => a.t - b.t); const half = Math.floor(evD.length / 2);
        const s1 = stat(evD.slice(0, half), h, TFMS[tf]), s2 = stat(evD.slice(half), h, TFMS[tf]);
        all.push({ name, tf, h, sd, sc, s1, s2 });
      }
    }
  }
  const f = (x, w = 6, d = 2) => (x * 100).toFixed(d).padStart(w);
  all.sort((a, b) => Math.abs(b.sd.t) - Math.abs(a.sd.t));
  const exp3 = all.length * 0.0027, exp36 = all.length * 0.0003;
  log(`ZDARZENIA (w obie strony) – ${all.length} testów (6 zdarzeń × 6 interwałów × 4 horyzonty, h w świecach); odkrycie: BTC/ETH/SOL, potwierdzenie: inne pary`);
  log(`|t| ≥ 3: ${all.filter(a => Math.abs(a.sd.t) >= 3).length} (przypadkiem oczekiwane ~${exp3.toFixed(1)}); |t| ≥ 3,6 (próg Bonferroniego): ${all.filter(a => Math.abs(a.sd.t) >= 3.6).length} (oczekiwane ~${exp36.toFixed(2)})`);
  log('t > 0: kierunek "po zdarzeniu" (RSI<20 = long, ruch w górę = long itd.) działa; t < 0: działa ODWROTNIE.');
  log('kolumny: zdarzenie interwał h | odkrycie: n, korekta dryfu %/transakcję, t, netto surowe % (po opłacie 0,1%) | połowy t | potwierdzenie: n, korekta %, t, netto %');
  for (const a of all.slice(0, 25)) {
    const sc = a.sc ? `${String(a.sc.n).padStart(5)} ${f(a.sc.adj)} t=${a.sc.t.toFixed(1).padStart(5)} ${f(a.sc.net)}` : '  brak';
    log(`${a.name.padEnd(12)} ${a.tf.padEnd(3)} h=${String(a.h).padStart(2)} | ${String(a.sd.n).padStart(5)} ${f(a.sd.adj)} t=${a.sd.t.toFixed(1).padStart(5)} ${f(a.sd.net)} | poł. ${a.s1 ? a.s1.t.toFixed(1) : '-'}/${a.s2 ? a.s2.t.toFixed(1) : '-'} | potw. ${sc}`);
  }
  log('\nPodsumowanie wg zdarzenia (średnia t po wszystkich interwałach i horyzontach; kierunek stały?):');
  for (const name of Object.keys(EVENTS)) { const s = all.filter(a => a.name === name), m = s.reduce((x, a) => x + a.sd.t, 0) / s.length, pos = s.filter(a => a.sd.t > 0).length; log(`${name.padEnd(12)} średnie t ${m.toFixed(2).padStart(6)}, dodatnie t w ${pos}/${s.length} testach, najlepsze netto surowe ${f(Math.max(...s.map(a => a.sd.net)))}%`); }
  if (outFile) fs.writeFileSync(outFile, lines.join('\n') + '\n');
  return all;
}
module.exports = { main, EVENTS, collect, stat };
if (require.main === module) main(process.argv[2]);
