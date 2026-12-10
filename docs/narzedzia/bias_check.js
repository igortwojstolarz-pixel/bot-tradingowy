const B = require('./backtest.js'), G = require('./grid.js');
const P = require('../patterns.js');
function run(sig, seeds) {
  const out = {};
  for (const [name, cell] of [['SL 8ATR/TP 12R', G.cells.find(c => c.name === 'SL 8ATR/TP 12R')], ['SL 2.5ATR/TP 3R', G.cells.find(c => c.name === 'SL 2.5ATR/TP 3R')], ['SL 5%/TP 15%', G.cells.find(c => c.name === 'SL 5.0%/TP 15%')]]) {
    let L = 0, S = 0, n = 0, Lg = 0, Sg = 0;
    for (let seed = 1; seed <= seeds; seed++) {
      const c = B.synthetic(8000, seed, sig, 4 * 3600e3), A = P.atr(c, 14);
      for (let i = 100; i < c.length - 310; i += 50) {
        const e = i + 1, entry = c[e].o, s = { atr: A[i], entry };
        const [d, td] = G.cellDist(cell, s);
        const fee = 0.001 * entry / d;
        const rl = G.resolve(G.pathOf(c, e, true), d, td, entry, true), rs = G.resolve(G.pathOf(c, e, false), d, td, entry, false);
        L += rl - fee; S += rs - fee; Lg += rl; Sg += rs; n++;
      }
    }
    out[name] = `long ${(L / n).toFixed(3)} short ${(S / n).toFixed(3)} (brutto ${(Lg / n).toFixed(3)} / ${(Sg / n).toFixed(3)}) n=${n}`;
  }
  return out;
}
for (const sig of [0.012, 0.004, 0.0012]) { console.log('sigma/świecę =', sig); console.log(run(sig, 20)); }
