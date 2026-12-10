/* Donchian: rozbicie long/short, obsunięcie, osobno stare i nowe pary. node trend_check.js */
'use strict';
const fs = require('fs'), B = require('./backtest.js'), T = require('./trend.js');
const TFMS = { '4H': 144e5, '12H': 432e5, '1D': 864e5 };
const OLD = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT'], NEW = ['XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT', 'BNBUSDT', 'AVAXUSDT'];
const mean = a => a.length ? a.reduce((x, y) => x + y, 0) / a.length : NaN;
const tt = a => { if (a.length < 4) return NaN; const m = mean(a), sd = Math.sqrt(a.reduce((x, y) => x + (y - m) ** 2, 0) / (a.length - 1)); return m / (sd / Math.sqrt(a.length)); };
function block(name, syms, tf, N) {
  let all = [], dds = [], ann = [], bh = [];
  for (const s of syms) {
    const f = `data/${s}_${tf}.csv`; if (!fs.existsSync(f)) continue;
    const c = B.loadCsv(f), yrs = c.length * TFMS[tf] / 3.156e10, tr = T.donchian(c, N, 3);
    let eq = 0, peak = 0, dd = 0; for (const x of tr.sort((a, b) => a.t - b.t)) { eq += x.ret; peak = Math.max(peak, eq); dd = Math.min(dd, eq - peak); }
    all = all.concat(tr); dds.push(dd); ann.push(tr.reduce((x, y) => x + y.ret, 0) / yrs); bh.push((c[c.length - 1].c / c[0].o - 1) / yrs);
  }
  const L = all.filter(x => x.long).map(x => x.ret), S = all.filter(x => !x.long).map(x => x.ret), a = all.map(x => x.ret);
  console.log(`${name.padEnd(6)} ${tf.padEnd(3)} N=${String(N).padEnd(3)} n=${String(a.length).padStart(4)} | śr./transakcję ${(mean(a) * 100).toFixed(2).padStart(5)}% t=${tt(a).toFixed(1).padStart(4)} | LONG ${(mean(L) * 100).toFixed(2).padStart(5)}% (t ${tt(L).toFixed(1)}, n=${L.length}) | SHORT ${(mean(S) * 100).toFixed(2).padStart(5)}% (t ${tt(S).toFixed(1)}, n=${S.length}) | roczny netto śr. po parach ${(mean(ann) * 100).toFixed(0)}% vs kup-i-trzymaj ${(mean(bh) * 100).toFixed(0)}% | najgorsze obsunięcie (suma %, bez dźwigni) śr. ${(mean(dds) * 100).toFixed(0)}%, najgorsze ${(Math.min(...dds) * 100).toFixed(0)}%`);
}
for (const tf of ['4H', '12H', '1D']) for (const N of [20, 55, 100]) { block('STARE', OLD, tf, N); block('NOWE', NEW, tf, N); }
