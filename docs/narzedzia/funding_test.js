/* Funding jako sygnał kontrariański: czy skrajnie wysoki/niski funding przewiduje ruch w kolejnych 8/24 h?
 * Dane: historia funding Bitget (tylko ~90 dni wstecz), świece H4. Funding znany w momencie rozliczenia; wejście na zamknięciu tej świecy.
 * node funding_test.js BTCUSDT,ETHUSDT,... */
'use strict';
const fs = require('fs'), B = require('./backtest.js');
const syms = (process.argv[2] || 'BTCUSDT,ETHUSDT,SOLUSDT,XRPUSDT,ADAUSDT,LINKUSDT,DOGEUSDT').split(',');
const FEE = 0.001;
const rows = [];
for (const s of syms) {
  const c = B.loadCsv(`data/${s}_4H.csv`), idx = new Map(c.map((b, i) => [b.t, i]));
  const f = fs.readFileSync(`data/${s}_funding.csv`, 'utf8').trim().split('\n').slice(1).map(l => l.split(',').map(Number));
  const rates = f.map(x => x[1]);
  for (const [t, r] of f) {
    // świeca H4 zaczynająca się w momencie rozliczenia -> znamy jej otwarcie; wejście na otwarciu tej świecy
    const i = idx.get(t); if (i === undefined || i + 6 >= c.length) continue;
    const e = c[i].o;
    rows.push({ s, t, r, ret8: c[i + 2].o / e - 1, ret24: c[i + 6].o / e - 1 });
  }
}
console.log(`obserwacji: ${rows.length}, pary: ${syms.length}, okres: ${new Date(Math.min(...rows.map(x => x.t))).toISOString().slice(0, 10)} .. ${new Date(Math.max(...rows.map(x => x.t))).toISOString().slice(0, 10)}`);
const mean = a => a.reduce((x, y) => x + y, 0) / a.length;
const sd = a => { const m = mean(a); return Math.sqrt(a.reduce((x, y) => x + (y - m) ** 2, 0) / (a.length - 1)); };
const tstat = a => a.length > 3 ? mean(a) / (sd(a) / Math.sqrt(a.length)) : 0;
const rates = rows.map(x => x.r).sort((a, b) => a - b), q = p => rates[Math.floor(p * (rates.length - 1))];
console.log(`funding: min ${(q(0) * 100).toFixed(4)}% mediana ${(q(.5) * 100).toFixed(4)}% max ${(q(1) * 100).toFixed(4)}%  (dolny/górny kwintyl: ${(q(.2) * 100).toFixed(4)}% / ${(q(.8) * 100).toFixed(4)}%)`);
for (const h of ['ret8', 'ret24']) {
  console.log(`\n--- horyzont ${h === 'ret8' ? '8 h' : '24 h'}: średni zwrot w kwintylach funding (od najniższego), % brutto ---`);
  const bins = [0, .2, .4, .6, .8, 1].map(p => q(p));
  for (let k = 0; k < 5; k++) {
    const sub = rows.filter(x => x.r >= bins[k] && (k === 4 ? x.r <= bins[5] : x.r < bins[k + 1])).map(x => x[h]);
    console.log(`Q${k + 1} n=${sub.length} śr. ${(mean(sub) * 100).toFixed(3)}%  t=${tstat(sub).toFixed(1)}`);
  }
  // strategia: Q5 (funding wysoki) -> short, Q1 (niski) -> long
  const hi = rows.filter(x => x.r >= q(.8)), lo = rows.filter(x => x.r <= q(.2));
  const net = hi.map(x => -x[h] - FEE).concat(lo.map(x => x[h] - FEE));
  const base = rows.map(x => x[h]);
  const netCoin = []; // porównanie: sam dryf rynku (średni zwrot wszystkich)
  console.log(`kontrarian (short przy górnym, long przy dolnym kwintylu): n=${net.length}, śr. netto ${(mean(net) * 100).toFixed(3)}%, t=${tstat(net).toFixed(1)}; średni zwrot rynku w tym okresie ${(mean(base) * 100).toFixed(3)}%`);
  // korelacja
  const x = rows.map(r => r.r), y = rows.map(r => r[h]), mx = mean(x), my = mean(y);
  const cor = x.reduce((a, v, i) => a + (v - mx) * (y[i] - my), 0) / Math.sqrt(x.reduce((a, v) => a + (v - mx) ** 2, 0) * y.reduce((a, v) => a + (v - my) ** 2, 0));
  console.log(`korelacja funding vs zwrot: ${cor.toFixed(3)} (przy n=${rows.length} szum ≈ ±${(2 / Math.sqrt(rows.length)).toFixed(3)}, a pary są skorelowane, więc realny szum większy)`);
}
