/* Sprawdzenie na NOWYCH parach (nieużytych przy wyborze hipotezy): młot odwrotnie, stop = koniec młota + m × knot.
 * node inverse_oos.js plik:4 ... */
'use strict';
const B = require('./backtest.js'), H = require('./hammer_test.js');
const files = process.argv.slice(2).map(x => { const [f, h] = x.split(':'); return { f, h: +h || 4, c: B.loadCsv(f) }; });
const mean = a => a.reduce((x, y) => x + y, 0) / (a.length || 1);
for (const m of [0.5, 1]) {
  const rng = H.mulberry32(3), all = [];
  for (const x of files) { const r = H.collect(x.c, x.h, m, rng); r.forEach(y => { y.src = x.f.split('/').pop().replace('USDT_4H.csv', ''); }); all.push(...r); }
  console.log(`\n######## NOWE PARY, stop = koniec młota + ${m} × knot (H4), n=${all.length}`);
  H.table(all, 'wszystkie nowe pary razem');
  for (const k of [2, 4]) {
    const net = r => r.inv[k].R - r.feeR;
    const per = [...new Set(all.map(r => r.src))].map(s => s + ' ' + mean(all.filter(r => r.src === s).map(net)).toFixed(2)).join(' | ');
    const thin = []; for (const s of [...new Set(all.map(r => r.src))]) { let last = -1e9; for (const r of all.filter(r => r.src === s).sort((a, b) => a.i - b.i)) if (r.i - last >= 12) { thin.push(r); last = r.i; } }
    const tm = mean(thin.map(net)), sd = Math.sqrt(mean(thin.map(r => (net(r) - tm) ** 2)));
    console.log(`odwrotnie ${k}R wg par: ${per} | bez nakładania n=${thin.length} śr. ${tm.toFixed(3)} t=${(tm / (sd / Math.sqrt(thin.length))).toFixed(1)}`);
  }
}
