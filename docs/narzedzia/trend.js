/* Podążanie za trendem bez patternów: wybicie kanału Donchiana N świec (long i short), wyjście przy wybiciu przeciwnego kanału N/2
 * lub trailing stopie 3 ATR; wejście na otwarciu następnej świecy; opłata 0,1% pozycji za transakcję; bez dźwigni.
 * Parametry w ŚWIECACH, więc ta sama logika działa na każdym interwale.
 * node trend.js BTCUSDT,ETHUSDT,SOLUSDT 1m,5m,15m,30m,1H,4H,12H,1D wyniki.txt */
'use strict';
const fs = require('fs');
const B = require('./backtest.js');
const P = require(fs.existsSync(__dirname + '/patterns.js') ? './patterns.js' : '../patterns.js');
const FEE = 0.001, TF_MS = { '1m': 6e4, '5m': 3e5, '15m': 9e5, '30m': 18e5, '1H': 36e5, '4H': 144e5, '12H': 432e5, '1D': 864e5 };

function donchian(c, N, trailAtr) {
  const A = P.atr(c, 14), M = Math.max(2, Math.round(N / 2)), trades = [];
  let pos = null;
  for (let i = Math.max(N, 20); i < c.length - 1; i++) {
    let hiN = -Infinity, loN = Infinity, hiM = -Infinity, loM = Infinity;
    for (let j = i - N; j < i; j++) { if (c[j].h > hiN) hiN = c[j].h; if (c[j].l < loN) loN = c[j].l; }
    for (let j = i - M; j < i; j++) { if (c[j].h > hiM) hiM = c[j].h; if (c[j].l < loM) loM = c[j].l; }
    const b = c[i];
    if (pos) {
      pos.ext = pos.long ? Math.max(pos.ext, b.c) : Math.min(pos.ext, b.c);
      const stopHit = pos.long ? b.c < pos.ext - trailAtr * pos.atr : b.c > pos.ext + trailAtr * pos.atr;
      const chanExit = pos.long ? b.c < loM : b.c > hiM;
      if (stopHit || chanExit) {
        const x = c[i + 1].o, r = (pos.long ? x / pos.entry - 1 : pos.entry / x - 1) - FEE;
        trades.push({ t: pos.t, ret: r, bars: i + 1 - pos.i0, long: pos.long }); pos = null;
      }
    }
    if (!pos && A[i] > 0) {
      if (b.c > hiN) pos = { long: true, entry: c[i + 1].o, ext: b.c, atr: A[i], t: c[i + 1].t, i0: i + 1 };
      else if (b.c < loN) pos = { long: false, entry: c[i + 1].o, ext: b.c, atr: A[i], t: c[i + 1].t, i0: i + 1 };
    }
  }
  return trades;
}

function summarize(tr, years) {
  const n = tr.length; if (n < 5) return null;
  const m = tr.reduce((x, y) => x + y.ret, 0) / n, sd = Math.sqrt(tr.reduce((x, y) => x + (y.ret - m) ** 2, 0) / (n - 1));
  const ts = tr.map(x => x.t).sort((a, b) => a - b), mid = ts[Math.floor(n / 2)];
  const half = (f) => tr.filter(f).reduce((x, y) => x + y.ret, 0) / years * 2;
  return { n, mean: m, t: sd > 0 ? m / (sd / Math.sqrt(n)) : 0, win: tr.filter(x => x.ret > 0).length / n, annual: tr.reduce((x, y) => x + y.ret, 0) / years, h1: half(x => x.t < mid), h2: half(x => x.t >= mid), perYear: n / years, bars: tr.reduce((x, y) => x + y.bars, 0) / n };
}

function run(symbols, tfs, outFile) {
  const lines = []; const log = x => { lines.push(x); console.log(x); };
  for (const tf of tfs) {
    const data = symbols.map(s => ({ s, f: `data/${s}_${tf}.csv` })).filter(x => fs.existsSync(x.f)).map(x => ({ s: x.s, c: B.loadCsv(x.f) }));
    if (!data.length) continue;
    log(`\n=========== ${tf} (${data.map(d => d.s.slice(0, 3) + ':' + d.c.length).join(' ')}) ===========`);
    const bh = data.map(d => { const yrs = d.c.length * TF_MS[tf] / 3.156e10; return `${d.s.slice(0, 3)} ${((d.c[d.c.length - 1].c / d.c[0].o - 1) / yrs * 100).toFixed(0)}%/rok`; }).join(' ');
    log('kup-i-trzymaj (arytm. roczny): ' + bh);
    log('N świec | pary razem: transakcji/rok, śr. netto %/transakcja, t, win, śr. czas (świece) | zwrot roczny netto % (bez dźwigni) 1.poł/2.poł | wg par: roczny netto %');
    for (const N of [20, 55, 100, 200]) {
      const all = [], per = [];
      let yrsTot = 0;
      for (const d of data) {
        const yrs = d.c.length * TF_MS[tf] / 3.156e10, tr = donchian(d.c, N, 3); yrsTot += yrs;
        all.push(...tr); const sm = summarize(tr, yrs); per.push(sm ? `${d.s.slice(0, 3)} ${(sm.annual * 100).toFixed(0)}%` : `${d.s.slice(0, 3)} -`);
      }
      const sm = summarize(all, yrsTot / data.length * data.length / data.length);
      if (!sm) { log(`${String(N).padStart(4)}    za mało transakcji`); continue; }
      // sm.annual liczone na rok pojedynczej pary: dzielimy przez liczbę par
      const ann = sm.annual / data.length, a1 = sm.h1 / data.length, a2 = sm.h2 / data.length;
      log(`${String(N).padStart(4)}    | ${(sm.perYear / data.length).toFixed(0).padStart(5)}/rok ${(sm.mean * 100).toFixed(2).padStart(6)}% t=${sm.t.toFixed(1).padStart(4)} win ${(sm.win * 100).toFixed(0)}% śr.${sm.bars.toFixed(0)} św. | ${(ann * 100).toFixed(0).padStart(5)}% (${(a1 * 100).toFixed(0)}/${(a2 * 100).toFixed(0)}) | ${per.join(' ')}`);
    }
  }
  if (outFile) fs.writeFileSync(outFile, lines.join('\n') + '\n');
}
module.exports = { donchian, summarize, run };
if (require.main === module) { const [a, b, o] = process.argv.slice(2); run(a.split(','), b.split(','), o); }
