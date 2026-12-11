/* Odporność trendu: gładkość względem N, okres sprzed 2021 (BTC+ETH D1), wynik kroczący po latach. node robust.js [wyniki.txt] */
'use strict';
const fs = require('fs'), PF = require('./portfolio.js');
const lines = []; const log = x => { lines.push(x); console.log(x); };
log('--- Gładkość względem N (long+short, ryzyko 1%, G=2, opłata 0,12%, funding 0,01%/8h), od 2021-01-01 ---');
for (const tf of ['12H', '1D']) {
  const data = PF.loadAll(tf);
  for (const N of [10, 20, 30, 40, 55, 70, 100, 150, 200]) log(PF.row(`${tf} N=${N}`, PF.metrics(PF.dailyize(PF.simulate(data, tf, N, {})))));
}
log('\n--- Okres sprzed 2021 (poza próbą użytą do wyboru N): BTC+ETH, D1, 2019-08-01 .. 2020-12-31 ---');
const t0 = Date.UTC(2019, 7, 1), t1 = Date.UTC(2020, 11, 31);
const d = PF.loadAll('1D', ['BTCUSDT', 'ETHUSDT']);
const bm = PF.benchmarks(t0, t1, ['BTCUSDT', 'ETHUSDT']);
log(PF.row('BTC kup-i-trzymaj', bm.btc)); log(PF.row('BTC+ETH równo ważone', bm.ew));
for (const N of [20, 55, 100]) log(PF.row(`1D N=${N} long+short`, PF.metrics(PF.dailyize(PF.simulate(d, '1D', N, { t0, t1 })))));
log('\n--- Tylko BTC (jedna para), 1D i 12H, od 2021 ---');
for (const tf of ['12H', '1D']) { const b = PF.loadAll(tf, ['BTCUSDT']); for (const N of [20, 55, 100]) log(PF.row(`BTC ${tf} N=${N}`, PF.metrics(PF.dailyize(PF.simulate(b, tf, N, {}))))); }
if (process.argv[2]) fs.writeFileSync(process.argv[2], lines.join('\n') + '\n');
