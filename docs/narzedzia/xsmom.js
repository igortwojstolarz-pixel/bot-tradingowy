/* Siła względna między parami (dzienne świece): co H dni szereguj pary wg zwrotu z ostatnich L dni; long na top-k, short na bottom-k
 * (rynkowo neutralnie: 1 long + 1 short), albo ODWROTNIE (reversal). Sygnał z zamknięcia dnia d, wejście na otwarciu d+1, trzymanie H dni.
 * Opłata taker 0,06% za stronę od zmiany wag, funding pominięty. Uwaga: koszyk to dzisiejsze pary (błąd przeżywalności).
 * node xsmom.js [wyniki.txt] */
'use strict';
const fs = require('fs'), B = require('./backtest.js');
const PAIRS = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT', 'BNBUSDT', 'AVAXUSDT'];
const DAY = 864e5, FEE_SIDE = 0.0006, T0 = Date.UTC(2021, 0, 1);
const D = {}; for (const s of PAIRS) { const c = B.loadCsv(`data/${s}_1D.csv`); D[s] = new Map(c.map(b => [Math.floor(b.t / DAY), b])); }
const days = [...new Set([].concat(...Object.values(D).map(m => [...m.keys()])))].sort((a, b) => a - b).filter(d => d * DAY >= T0);
function tstat(v) { const n = v.length, m = v.reduce((a, b) => a + b, 0) / n, sd = Math.sqrt(v.reduce((a, b) => a + (b - m) ** 2, 0) / (n - 1)); return m / (sd / Math.sqrt(n)); }
function run(L, H, k, sign, longOnly) {
  const rets = [], times = []; let prev = {}; // prev: wagi
  for (let ix = 0; ix < days.length; ix += H) {
    const d = days[ix], avail = [];
    for (const s of PAIRS) { const b = D[s].get(d), p = D[s].get(d - L), o1 = D[s].get(d + 1), o2 = D[s].get(d + 1 + H); if (b && p && o1 && o2) avail.push({ s, sc: b.c / p.c - 1, r: o2.o / o1.o - 1 }); }
    if (avail.length < 2 * k + 1) continue;
    avail.sort((a, b) => sign * (b.sc - a.sc)); // sign = +1: momentum (najwyższy zwrot na górze); −1: reversal
    const w = {}; for (let i = 0; i < k; i++) w[avail[i].s] = 1 / k; if (!longOnly) for (let i = 0; i < k; i++) w[avail[avail.length - 1 - i].s] = -1 / k;
    let turn = 0; for (const s of new Set([...Object.keys(w), ...Object.keys(prev)])) turn += Math.abs((w[s] || 0) - (prev[s] || 0));
    let g = 0; for (const a of avail) g += (w[a.s] || 0) * a.r;
    rets.push({ gross: g, net: g - turn * FEE_SIDE, ew: avail.reduce((x, a) => x + a.r, 0) / avail.length }); times.push(d); prev = w;
  }
  return rets;
}
const lines = []; const log = x => { lines.push(x); console.log(x); };
const f = x => (x * 100).toFixed(2).padStart(6);
log(`SIŁA WZGLĘDNA (D1, ${PAIRS.length} par, od 2021-01-01), long top-3 / short bottom-3, opłata taker 0,06% za stronę; "mom" = kupuj najsilniejsze, "rev" = kupuj najsłabsze`);
log('L = okno zwrotu (dni), H = trzymanie (dni). Wynik: średnio na okres, brutto/netto, t (netto), Sharpe roczny netto, netto w 1./2. połowie, liczba okresów');
const all = [];
for (const L of [3, 7, 14, 30, 60, 90]) for (const H of [1, 3, 7, 14]) for (const sign of [1, -1]) {
  const r = run(L, H, 3, sign, false); const net = r.map(x => x.net), g = r.map(x => x.gross), m = net.reduce((a, b) => a + b, 0) / net.length, sd = Math.sqrt(net.reduce((a, b) => a + (b - m) ** 2, 0) / (net.length - 1));
  const h = Math.floor(net.length / 2), mh = a => a.reduce((x, y) => x + y, 0) / a.length;
  all.push({ L, H, sign, n: net.length, gross: mh(g), net: m, t: tstat(net), sharpe: m / sd * Math.sqrt(365 / H), h1: mh(net.slice(0, h)), h2: mh(net.slice(h)) });
}
all.sort((a, b) => b.t - a.t);
log(`testów: ${all.length} (24 kombinacje × 2 kierunki; kierunki są lustrzane, więc niezależnych 24); próg Bonferroniego |t| ≥ 3,0`);
for (const a of all.slice(0, 8).concat(all.slice(-4))) log(`${a.sign > 0 ? 'mom' : 'rev'} L=${String(a.L).padStart(2)} H=${String(a.H).padStart(2)} | n=${String(a.n).padStart(3)} brutto ${f(a.gross)}% netto ${f(a.net)}% t=${a.t.toFixed(1).padStart(5)} Sharpe ${a.sharpe.toFixed(2).padStart(5)} | poł. ${f(a.h1)}% / ${f(a.h2)}%`);
const mom = all.filter(a => a.sign > 0), pos = mom.filter(a => a.net > 0).length;
log(`\nmomentum: dodatnie netto w ${pos}/${mom.length} kombinacji; średnie netto ${f(mom.reduce((x, a) => x + a.net, 0) / mom.length)}% na okres; reversal: dodatnie w ${all.filter(a => a.sign < 0 && a.net > 0).length}/24`);
// ile daje "long only top-3" vs koszyk równo ważony dla najlepszej kombinacji momentum
const best = mom.sort((a, b) => b.t - a.t)[0], lo = run(best.L, best.H, 3, 1, true), mean = a => a.reduce((x, y) => x + y, 0) / a.length;
log(`najlepsze momentum L=${best.L} H=${best.H}: long top-3 netto ${f(mean(lo.map(x => x.net)))}% na okres vs koszyk równo ważony ${f(mean(lo.map(x => x.ew)))}% (bez opłat)`);
if (process.argv[2]) fs.writeFileSync(process.argv[2], lines.join('\n') + '\n');
