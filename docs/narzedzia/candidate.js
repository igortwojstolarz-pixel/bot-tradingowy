/* Sprawdzenie kandydata z siatki: node candidate.js TF grupa "SL 3.0%/TP 15%" zgodnie|odwrotnie PARY
 * Pokazuje wynik netto (R) w całości, w połowach czasu, w latach i dla każdej pary oraz nadwyżkę nad rzutem monetą. */
'use strict';
const fs = require('fs'), G = require('./grid.js'), B = require('./backtest.js');
const [tf, grp, cellName, way, symStr] = process.argv.slice(2), syms = symStr.split(',');
const cell = G.cells.find(c => c.name === cellName); if (!cell) { console.log('brak komórki', cellName); process.exit(1); }
const FEE = 0.001, rows = [];
for (const s of syms) {
  const f = `data/${s}_${tf}.csv`; if (!fs.existsSync(f)) { console.log('brak', f); continue; }
  const sigs = G.gather(B.loadCsv(f), tf)[grp];
  for (const x of sigs) {
    const [d, td] = G.cellDist(cell, x), fee = FEE * x.entry / d;
    const rl = G.resolve(x.pl, d, td, x.entry, true), rs = G.resolve(x.ps, d, td, x.entry, false);
    const rd = x.long ? rl : rs, ri = x.long ? rs : rl, pick = way === 'zgodnie' ? rd : ri;
    rows.push({ s, t: x.t, net: pick - fee, exc: (way === 'zgodnie' ? (rd - ri) : (ri - rd)) / 2, flip: (rl + rs) / 2 - fee });
  }
}
rows.sort((a, b) => a.t - b.t);
const mean = a => a.length ? a.reduce((x, y) => x + y, 0) / a.length : NaN;
const tt = a => { if (a.length < 4) return NaN; const m = mean(a), sd = Math.sqrt(a.reduce((x, y) => x + (y - m) ** 2, 0) / (a.length - 1)); return m / (sd / Math.sqrt(a.length)); };
const line = (name, r) => console.log(`${name.padEnd(12)} n=${String(r.length).padStart(5)} netto ${mean(r.map(x => x.net)).toFixed(3).padStart(7)}R (t ${tt(r.map(x => x.net)).toFixed(1).padStart(4)}) | nadwyżka nad monetą ${mean(r.map(x => x.exc)).toFixed(3).padStart(7)}R (t ${tt(r.map(x => x.exc)).toFixed(1).padStart(4)}) | rzut monetą ${mean(r.map(x => x.flip)).toFixed(3).padStart(7)}R`);
console.log(`### ${tf} ${grp} ${cellName} ${way}  pary: ${syms.join(',')}`);
line('RAZEM', rows);
const h = Math.floor(rows.length / 2); line('1. połowa', rows.slice(0, h)); line('2. połowa', rows.slice(h));
const yrs = [...new Set(rows.map(x => new Date(x.t).getUTCFullYear()))]; for (const y of yrs) line(String(y), rows.filter(x => new Date(x.t).getUTCFullYear() === y));
for (const s of syms) line(s, rows.filter(x => x.s === s));
