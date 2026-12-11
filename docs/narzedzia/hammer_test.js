/* Test młota: stop = skrajny koniec młota + m × długość knota (m = 0, 0,5, 1), wejście na otwarciu następnej świecy.
 * Mierzy, jak często cena dochodzi do +1R, +2R, +3R, +4R PRZED stopem (SL ma pierwszeństwo w tej samej świecy),
 * i porównuje z placebo: te same świece i ten sam dystans stopu, ale losowy kierunek.
 * Pod zerowym dryfem szansa dojścia do kR przed -1R wynosi 1/(k+1): 50%, 33%, 25%, 20% (przed opłatami).
 * Użycie: node hammer_test.js plik1.csv:4 plik2.csv:4 ...   (po dwukropku godziny interwału) */
'use strict';
const fs = require('fs');
const B = require('./backtest.js');
const P = require(fs.existsSync(__dirname + '/patterns.js') ? './patterns.js' : '../patterns.js');
const FEE = 0.001, MAXBARS = 60, KS = [1, 2, 3, 4];

function mulberry32(a) { return function () { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

// wynik pojedynczej transakcji w R (przed opłatą): +k gdy cel, -1 gdy stop, częściowy gdy upłynął czas
function outcome(c, e, long, entry, dist, k) {
  const sl = long ? entry - dist : entry + dist, tp = long ? entry + k * dist : entry - k * dist;
  let last = e;
  for (let j = e; j < c.length && j <= e + MAXBARS; j++) {
    last = j;
    if (long ? c[j].l <= sl : c[j].h >= sl) return { R: -1, hit: false };
    if (long ? c[j].h >= tp : c[j].l <= tp) return { R: k, hit: true };
  }
  return { R: (long ? c[last].c - entry : entry - c[last].c) / dist, hit: false };
}

function collect(c, tfHours, m, rng) {
  const det = P.detect(c), A = det.atr, bias = P.htfBias(c, tfHours === 24 ? 7 : Math.round(24 / tfHours), 50), out = [];
  for (const s of det.signals) {
    if (s.type !== 'hammer') continue;
    const e = s.i + 1; if (e >= c.length) continue;
    const b = c[s.i], long = s.dir === 'long', entry = c[e].o, a = A[s.i];
    const wick = long ? Math.min(b.o, b.c) - b.l : b.h - Math.max(b.o, b.c);
    const sl = long ? b.l - m * wick : b.h + m * wick, dist = long ? entry - sl : sl - entry;
    if (!(dist >= 0.3 * a) || dist > 6 * a) continue;
    const trendOk = long ? bias[s.i] > 0 : bias[s.i] < 0;
    const rec = { i: s.i, t: c[e].t, zone: s.atZone, trend: trendOk, feeR: FEE * entry / dist, distPct: dist / entry, k: {}, inv: {}, plc: {} };
    for (const k of KS) rec.k[k] = outcome(c, e, long, entry, dist, k);
    // ODWRÓCENIE: wejście w przeciwną stronę, stop po przeciwnej stronie w tym samym dystansie, cele kR tak samo
    for (const k of KS) rec.inv[k] = outcome(c, e, !long, entry, dist, k);
    // placebo: 20 losowych kierunków, ten sam dystans
    for (const k of KS) { let h = 0, r = 0; for (let q = 0; q < 20; q++) { const o = outcome(c, e, rng() < 0.5, entry, dist, k); h += o.hit ? 1 : 0; r += o.R; } rec.plc[k] = { hit: h / 20, R: r / 20 }; }
    out.push(rec);
  }
  return out;
}

function table(recs, title) {
  if (recs.length < 20) { console.log(title + ': za mało (n=' + recs.length + ')'); return; }
  const n = recs.length, feeR = recs.reduce((x, r) => x + r.feeR, 0) / n, dp = recs.reduce((x, r) => x + r.distPct, 0) / n;
  console.log(`${title}: n=${n}, śr. stop ${(dp * 100).toFixed(1)}% ceny, opłata ${feeR.toFixed(3)}R`);
  for (const k of KS) {
    const hit = recs.filter(r => r.k[k].hit).length / n, se = Math.sqrt(hit * (1 - hit) / n);
    const ih = recs.filter(r => r.inv[k].hit).length / n, ise = Math.sqrt(ih * (1 - ih) / n);
    const plc = recs.reduce((x, r) => x + r.plc[k].hit, 0) / n, theory = 1 / (k + 1);
    const net = recs.reduce((x, r) => x + r.k[k].R - r.feeR, 0) / n, plcNet = recs.reduce((x, r) => x + r.plc[k].R - r.feeR, 0) / n;
    const inet = recs.reduce((x, r) => x + r.inv[k].R - r.feeR, 0) / n;
    const sd = Math.sqrt(recs.reduce((x, r) => x + (r.inv[k].R - r.feeR - inet) ** 2, 0) / (n - 1)), t = inet / (sd / Math.sqrt(n));
    console.log(`  ${k}R: zgodnie z młotem ${(hit * 100).toFixed(1).padStart(5)}% | ODWROTNIE ${(ih * 100).toFixed(1).padStart(5)}% ±${(1.96 * ise * 100).toFixed(1)} | placebo ${(plc * 100).toFixed(1).padStart(5)}% | teoria ${(theory * 100).toFixed(1)}% | netto R: zgodnie ${net.toFixed(3).padStart(6)}  odwrotnie ${inet.toFixed(3).padStart(6)} (t=${t.toFixed(1)})  placebo ${plcNet.toFixed(3).padStart(6)}`);
  }
}

module.exports = { collect, table, outcome, mulberry32, KS };

if (require.main === module) {
  const files = process.argv.slice(2).map(x => { const [f, h] = x.split(':'); return { f, h: +h || 4, c: B.loadCsv(f) }; });
  for (const m of [0.5, 0, 1]) {
    console.log(`\n######## stop = koniec młota + ${m} × knot`);
    for (const grp of [4, 24]) {
      const sel = files.filter(x => x.h === grp); if (!sel.length) continue;
      const rng = mulberry32(42), all = [];
      for (const x of sel) { const r = collect(x.c, x.h, m, rng); r.forEach(y => y.src = x.f); all.push(...r); }
      const name = grp === 4 ? 'H4 (BTC+ETH+SOL)' : 'D1 (BTC+ETH+SOL)';
      table(all, `\n[${name}] wszystkie młoty`);
      if (m === 0.5) {
        table(all.filter(r => r.zone), `[${name}] przy strefie swing`);
        table(all.filter(r => r.trend), `[${name}] z trendem wyższego interwału`);
        table(all.filter(r => r.zone && r.trend), `[${name}] strefa + trend`);
        for (const x of sel) table(all.filter(r => r.src === x.f), `[${name}] tylko ${x.f.split('/').pop()}`);
      }
    }
  }
}
