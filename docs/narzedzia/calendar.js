/* Efekty kalendarzowe w OBIE strony: godzina doby (UTC) na H1, dzień tygodnia na D1, sesje (Azja/Europa/USA).
 * Zwrot świecy o→c minus średnia pary; t liczone na średnich dobowych (korelacja między parami); odkrycie BTC/ETH/SOL, potwierdzenie inne pary.
 * Handel "w stronę efektu" kosztuje 0,1% (otwórz na otwarciu świecy, zamknij na zamknięciu). node calendar.js [wyniki.txt] */
'use strict';
const fs = require('fs'), B = require('./backtest.js');
const FEE = 0.001, DISC = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT'], CONF = ['XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT'];
const lines = []; const log = x => { lines.push(x); console.log(x); };
const load = (list, tf) => list.filter(s => fs.existsSync(`data/${s}_${tf}.csv`)).map(s => ({ s, c: B.loadCsv(`data/${s}_${tf}.csv`) }));
function tstat(clusters) { const n = clusters.length; if (n < 10) return NaN; const m = clusters.reduce((a, b) => a + b, 0) / n, sd = Math.sqrt(clusters.reduce((a, b) => a + (b - m) ** 2, 0) / (n - 1)); return m / (sd / Math.sqrt(n)); }
// klucz -> {adj: [..], day clusters}
function bucketStats(pairs, keyFn, dayFn) {
  const out = {};
  for (const p of pairs) {
    const mu = p.c.reduce((a, b) => a + (b.c / b.o - 1), 0) / p.c.length;
    for (const b of p.c) { const k = keyFn(b); if (k === null) continue; const r = b.c / b.o - 1 - mu, d = dayFn(b); const o = out[k] = out[k] || { days: new Map(), raw: 0, n: 0 }; const a = o.days.get(d) || [0, 0]; a[0] += r; a[1]++; o.days.set(d, a); o.raw += r + mu; o.n++; }
  }
  const res = {};
  for (const k in out) { const cl = [...out[k].days.entries()].sort((a, b) => a[0] - b[0]).map(([d, a]) => [d, a[0] / a[1]]); const v = cl.map(x => x[1]); const half = Math.floor(v.length / 2);
    res[k] = { n: out[k].n, adj: v.reduce((a, b) => a + b, 0) / v.length, t: tstat(v), t1: tstat(v.slice(0, half)), t2: tstat(v.slice(half)), raw: out[k].raw / out[k].n }; }
  return res;
}
const f = x => (x * 100).toFixed(3).padStart(7);
function report(title, disc, conf, keys, label, nTests) {
  log(`\n=== ${title} (${keys.length} testów; próg Bonferroniego |t| ≥ ${nTests >= 24 ? '3.1' : '2.9'}) ===`);
  log(`${label.padEnd(8)} | odkrycie BTC/ETH/SOL: n, korekta %, t, połowy t, netto po opłacie (kierunek efektu) | potwierdzenie: korekta %, t`);
  const rows = keys.map(k => ({ k, d: disc[k], c: conf[k] })).filter(r => r.d).sort((a, b) => Math.abs(b.d.t) - Math.abs(a.d.t));
  for (const r of rows.slice(0, 8)) log(`${String(r.k).padEnd(8)} | ${String(r.d.n).padStart(6)} ${f(r.d.adj)}% t=${r.d.t.toFixed(1).padStart(5)} (${r.d.t1.toFixed(1)}/${r.d.t2.toFixed(1)}) netto ${f(Math.abs(r.d.adj) - FEE)}% | ${r.c ? f(r.c.adj) + '% t=' + r.c.t.toFixed(1) : 'brak'}`);
  const z = rows.filter(r => Math.abs(r.d.t) >= 3).length; log(`|t| ≥ 3: ${z} z ${rows.length} (przypadkiem ~${(rows.length * 0.0027).toFixed(2)})`);
}
// godzina UTC na H1
{
  const d = load(DISC, '1H'), c = load(CONF, '1H'), day = b => Math.floor(b.t / 864e5);
  const keyH = b => new Date(b.t).getUTCHours();
  report('Godzina doby (UTC), świeca H1', bucketStats(d, keyH, day), bucketStats(c, keyH, day), [...Array(24).keys()], 'godz.', 24);
  const sess = b => { const h = new Date(b.t).getUTCHours(); return h < 8 ? 'Azja0-8' : h < 16 ? 'Eur8-16' : 'USA16-24'; };
  report('Sesje (UTC)', bucketStats(d, sess, day), bucketStats(c, sess, day), ['Azja0-8', 'Eur8-16', 'USA16-24'], 'sesja', 3);
  const wk = b => { const w = new Date(b.t).getUTCDay(); return (w === 0 || w === 6) ? 'weekend' : 'dzień roboczy'; };
  report('Weekend vs dni robocze (świece H1)', bucketStats(d, wk, day), bucketStats(c, wk, day), ['weekend', 'dzień roboczy'], 'okres', 2);
}
// dzień tygodnia na D1 (więcej par i dłuższa historia)
{
  const all = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT'], d = load(all, '1D'), c = load(['XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT', 'BNBUSDT', 'AVAXUSDT'], '1D'), day = b => Math.floor(b.t / 864e5);
  const names = ['niedz', 'pon', 'wt', 'śr', 'czw', 'pt', 'sob'], keyD = b => names[new Date(b.t).getUTCDay()];
  report('Dzień tygodnia (UTC), świeca D1', bucketStats(d, keyD, day), bucketStats(c, keyD, day), names, 'dzień', 7);
}
if (process.argv[2]) fs.writeFileSync(process.argv[2], lines.join('\n') + '\n');
