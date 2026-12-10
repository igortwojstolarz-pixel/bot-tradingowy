/* Kontrola odporności wyniku "młot odwrotnie": rozbicie na lata i pary oraz wersja bez nakładających się transakcji.
 * node inverse_check.js plik1.csv:4 plik2.csv:4 ... */
'use strict';
const B = require('./backtest.js'), H = require('./hammer_test.js');
const files = process.argv.slice(2).map(x => { const [f, h] = x.split(':'); return { f, h: +h || 4, c: B.loadCsv(f) }; });
const yr = t => new Date(t).getUTCFullYear();
const mean = a => a.reduce((x, y) => x + y, 0) / (a.length || 1);

for (const m of [0.5, 1]) for (const k of [2, 4]) {
  console.log(`\n######## ODWROTNIE, stop = koniec młota + ${m} × knot, cel ${k}R (H4, netto R po opłatach)`);
  const rng = H.mulberry32(1), all = [];
  for (const x of files.filter(x => x.h === 4)) { const r = H.collect(x.c, 4, m, rng); r.forEach(y => { y.src = x.f.split('/').pop().slice(0, 3); }); all.push(...r); }
  const net = r => r.inv[k].R - r.feeR;
  console.log('razem: n=' + all.length + ' śr. ' + mean(all.map(net)).toFixed(3));
  for (const s of ['BTC', 'ETH', 'SOL']) { const a = all.filter(r => r.src === s); console.log('  ' + s + ': n=' + a.length + ' śr. ' + mean(a.map(net)).toFixed(3)); }
  const years = [...new Set(all.map(r => yr(r.t)))].sort();
  console.log('  lata: ' + years.map(y => { const a = all.filter(r => yr(r.t) === y); return y + ' ' + mean(a.map(net)).toFixed(2) + ' (n=' + a.length + ')'; }).join(' | '));
  // bez nakładania: osobno dla każdej pary kolejne młoty co najmniej 12 świec od siebie
  const thin = [];
  for (const s of ['BTC', 'ETH', 'SOL']) { let last = -1e9; for (const r of all.filter(r => r.src === s).sort((a, b) => a.i - b.i)) if (r.i - last >= 12) { thin.push(r); last = r.i; } }
  const tm = mean(thin.map(net)), sd = Math.sqrt(mean(thin.map(r => (net(r) - tm) ** 2)));
  console.log(`  bez nakładania (≥12 świec odstępu): n=${thin.length} śr. ${tm.toFixed(3)} t=${(tm / (sd / Math.sqrt(thin.length))).toFixed(1)}`);
}
