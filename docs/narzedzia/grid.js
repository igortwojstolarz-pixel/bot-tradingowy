/* Szeroka siatka stopów i celów × interwały × patterny (kierunek zgodny / odwrócony / placebo).
 * Dla każdego sygnału liczymy raz ścieżkę ceny (maks. niekorzystne i korzystne wychylenie od wejścia), a potem
 * rozstrzygamy każdą komórkę siatki (stop, cel) wyszukiwaniem binarnym. SL ma pierwszeństwo w tej samej świecy.
 * Wejście na otwarciu następnej świecy po sygnale, opłata 0,1% pozycji, sygnały rozrzedzone (min. 50 świec odstępu).
 * node grid.js BTCUSDT,ETHUSDT,SOLUSDT 1m,5m,15m,30m,1H,4H,12H,1D wyniki.txt */
'use strict';
const fs = require('fs');
const B = require('./backtest.js');
const P = require(fs.existsSync(__dirname + '/patterns.js') ? './patterns.js' : '../patterns.js');

const FEE = 0.001, L = 300, COOLDOWN = 50, PLACEBO_SEEDS = 10;
const HTF = { '1m': 60, '5m': 12, '15m': 16, '30m': 8, '1H': 4, '4H': 6, '12H': 14, '1D': 7 };
const GROUPS = ['sweep', 'rejection', 'bos', 'choch', 'engulf', 'hammer', 'fakey', 'double', 'baza'];
const grp = t => (t === 'doublebottom' || t === 'doubletop') ? 'double' : t;

const cells = [];
for (const a of [0.5, 1, 1.5, 2.5, 3.5, 5, 8, 12]) for (const r of [1, 1.5, 2, 3, 5, 8, 12]) cells.push({ kind: 'ATR', s: a, r, name: `SL ${a}ATR/TP ${r}R` });
for (const p of [0.005, 0.01, 0.02, 0.03, 0.05, 0.09, 0.12]) for (const t of [0.01, 0.02, 0.03, 0.05, 0.09, 0.15, 0.21, 0.30]) if (t / p >= 0.5 && t / p <= 25) cells.push({ kind: 'PCT', s: p, t, name: `SL ${(p * 100).toFixed(1)}%/TP ${(t * 100).toFixed(0)}%` });
const stopKey = c => c.kind === 'ATR' ? `${c.s} ATR` : `${(c.s * 100).toFixed(1)}%`;

function mulberry32(a) { return function () { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

function pathOf(c, e, long) {
  const n = Math.min(L, c.length - e), adv = new Float64Array(n), fav = new Float64Array(n), entry = c[e].o;
  let a = 0, f = 0;
  for (let j = 0; j < n; j++) {
    const b = c[e + j];
    a = Math.max(a, long ? entry - b.l : b.h - entry); f = Math.max(f, long ? b.h - entry : entry - b.l);
    adv[j] = a; fav[j] = f;
  }
  return { adv, fav, n, closeEnd: c[e + n - 1].c };
}
function first(arr, n, x) { let lo = 0, hi = n; while (lo < hi) { const m = (lo + hi) >> 1; if (arr[m] >= x) hi = m; else lo = m + 1; } return lo; }
function resolve(p, d, td, entry, long) {
  const js = first(p.adv, p.n, d), jt = first(p.fav, p.n, td);
  if (js < p.n && js <= jt) return -1;
  if (jt < p.n) return td / d;
  return (long ? p.closeEnd - entry : entry - p.closeEnd) / d;
}
function cellDist(cell, s) { const d = cell.kind === 'ATR' ? cell.s * s.atr : cell.s * s.entry; const td = cell.kind === 'ATR' ? cell.r * d : cell.t * s.entry; return [d, td]; }

// zbiera rozrzedzone sygnały z danych jednej pary
function gather(c, tf) {
  const det = P.detect(c), A = det.atr, bias = P.htfBias(c, HTF[tf], 50), out = {};
  for (const g of GROUPS) out[g] = [];
  let sigs = det.signals.map(s => ({ i: s.i, g: grp(s.type), long: s.dir === 'long' }));
  const base = [];
  for (let i = 100; i < c.length - 2; i += COOLDOWN) if (bias[i] !== 0) base.push({ i, g: 'baza', long: bias[i] > 0 });
  sigs = sigs.concat(base).sort((a, b) => a.i - b.i);
  const last = {};
  for (const s of sigs) {
    if (s.i - (last[s.g] === undefined ? -1e9 : last[s.g]) < COOLDOWN) continue;
    const e = s.i + 1; if (e >= c.length - 5 || !(A[s.i] > 0)) continue;
    let flat = false; for (let j = Math.max(0, s.i - 14); j <= e; j++) if (c[j].h === c[j].l) { flat = true; break; }
    if (flat) continue; // martwe świece (brak handlu / luka w danych) psują ATR
    last[s.g] = s.i;
    out[s.g].push({ t: c[e].t, long: s.long, entry: c[e].o, atr: A[s.i], pl: pathOf(c, e, true), ps: pathOf(c, e, false) });
  }
  return out;
}

// jedno przejście: dla każdej komórki wynik zgodny z patternem, odwrotny, long, short i "rzut monetą"; nadwyżka d = (zgodnie - odwrotnie)/2
function evalAll(sigs) {
  const nC = cells.length, n = sigs.length, D = new Float64Array(nC * n);
  const acc = cells.map(() => ({ nd: 0, nd2: 0, ni: 0, ni2: 0, nf: 0, nf2: 0, nl: 0, ns: 0, gd: 0, gi: 0 }));
  for (let i = 0; i < n; i++) {
    const s = sigs[i];
    for (let k = 0; k < nC; k++) {
      const [d, td] = cellDist(cells[k], s), fee = FEE * s.entry / d;
      const rl = resolve(s.pl, d, td, s.entry, true), rs = resolve(s.ps, d, td, s.entry, false);
      const rd = s.long ? rl : rs, ri = s.long ? rs : rl, a = acc[k];
      a.nd += rd - fee; a.nd2 += (rd - fee) ** 2; a.ni += ri - fee; a.ni2 += (ri - fee) ** 2;
      const rf = (rl + rs) / 2 - fee; a.nf += rf; a.nf2 += rf * rf; a.nl += rl - fee; a.ns += rs - fee; a.gd += rd; a.gi += ri;
      D[k * n + i] = (rd - ri) / 2;
    }
  }
  const tt = (sum, sq) => { const m = sum / n, sd = Math.sqrt(Math.max(0, sq / n - m * m) * n / Math.max(1, n - 1)); return sd > 0 ? m / (sd / Math.sqrt(n)) : 0; };
  const res = acc.map((a, k) => {
    let sd = 0, sq = 0; for (let i = 0; i < n; i++) { const v = D[k * n + i]; sd += v; sq += v * v; }
    return { dir: a.nd / n, inv: a.ni / n, flip: a.nf / n, long: a.nl / n, short: a.ns / n, tDir: tt(a.nd, a.nd2), tInv: tt(a.ni, a.ni2), tFlip: tt(a.nf, a.nf2),
      exc: sd / n, tExc: tt(sd, sq), den: Math.sqrt(sq), gDir: a.gd / n, gInv: a.gi / n };
  });
  return { res, D, n };
}
// test permutacyjny: losowe odwracanie znaku nadwyżki (ten sam wektor dla wszystkich komórek); zwraca p95 i p99 maksimum |t| po komórkach
function permMax(ev, perms) {
  const { res, D, n } = ev, r = mulberry32(777), mx = [];
  const sg = new Int8Array(n);
  for (let q = 0; q < perms; q++) {
    for (let i = 0; i < n; i++) sg[i] = r() < 0.5 ? 1 : -1;
    let m = 0;
    for (let k = 0; k < res.length; k++) { if (!(res[k].den > 0)) continue; let s = 0; const o = k * n; for (let i = 0; i < n; i++) s += sg[i] * D[o + i]; m = Math.max(m, Math.abs(s) / res[k].den); }
    mx.push(m);
  }
  mx.sort((a, b) => a - b);
  return { p95: mx[Math.floor(0.95 * (mx.length - 1))], p99: mx[Math.floor(0.99 * (mx.length - 1))] };
}

function run(symbols, tfs, outFile, opts) {
  opts = opts || {};
  const lines = []; const log = x => { lines.push(x); console.log(x); };
  const mat = { flip: {}, long: {}, short: {} }, userCell = {}, flagged = [];
  const userIdx = cells.findIndex(c => c.kind === 'PCT' && Math.abs(c.s - 0.09) < 1e-9 && Math.abs(c.t - 0.21) < 1e-9);
  for (const tf of tfs) {
    const per = {}; for (const g of GROUPS) per[g] = [];
    const info = [];
    for (const sym of symbols) {
      const f = `data/${sym}_${tf}.csv`; if (!fs.existsSync(f)) { log(`# brak ${f}`); continue; }
      const c = B.loadCsv(f), got = gather(c, tf);
      for (const g of GROUPS) got[g].forEach(s => { s.sym = sym; per[g].push(s); });
      info.push(`${sym.slice(0, 3)}:${c.length}`);
    }
    log(`\n=================== ${tf} (świece ${info.join(' ')}) ===================`);
    log('grupa       n   | NADWYŻKA patternu nad rzutem monetą: najlepsza komórka, śr.R, t, p99 permutacji | kierunek -> śr.R netto w tej komórce | najlepsza netto (zgodnie / odwrotnie)');
    for (const g of GROUPS) {
      const sigs = per[g]; if (sigs.length < 60) { log(`${g.padEnd(10)} n=${sigs.length} za mało`); continue; }
      const ev = evalAll(sigs), res = ev.res;
      let bk = 0; for (let k = 1; k < res.length; k++) if (Math.abs(res[k].tExc) > Math.abs(res[bk].tExc)) bk = k;
      const pm = permMax(ev, opts.perms || 100);
      const win = res[bk].exc >= 0 ? 'zgodnie' : 'odwrotnie', netW = res[bk].exc >= 0 ? res[bk].dir : res[bk].inv;
      let bd = 0, bi = 0; for (let k = 1; k < res.length; k++) { if (res[k].dir > res[bd].dir) bd = k; if (res[k].inv > res[bi].inv) bi = k; }
      const flag = Math.abs(res[bk].tExc) > pm.p99 && netW > 0;
      log(`${g.padEnd(10)} ${String(sigs.length).padStart(5)} | ${cells[bk].name.padEnd(20)} exc ${res[bk].exc.toFixed(3).padStart(6)} t=${res[bk].tExc.toFixed(1).padStart(4)} p99=${pm.p99.toFixed(1)} | ${win} -> ${netW.toFixed(3)} ${flag ? '<<< PRZEKRACZA SZUM' : ''} | ${res[bd].dir.toFixed(3)} (${cells[bd].name}) / ${res[bi].inv.toFixed(3)} (${cells[bi].name})`);
      if (flag) flagged.push({ tf, g, win, cell: cells[bk].name, exc: res[bk].exc, t: res[bk].tExc, p99: pm.p99, net: netW, n: sigs.length });
      for (const m of ['flip', 'long', 'short']) cells.forEach((cell, k) => { const key = stopKey(cell); mat[m][key] = mat[m][key] || {}; (mat[m][key][tf] = mat[m][key][tf] || []).push(res[k][m]); });
      if (userIdx >= 0) { userCell[tf] = userCell[tf] || { f: [], l: [], s: [], n: 0 }; userCell[tf].f.push(res[userIdx].flip); userCell[tf].l.push(res[userIdx].long); userCell[tf].s.push(res[userIdx].short); userCell[tf].n += sigs.length; }
    }
  }
  const avg = a => a.reduce((x, y) => x + y, 0) / a.length;
  const names = { flip: 'LOSOWY KIERUNEK (rzut monetą, średnia po patternach i celach)', long: 'ZAWSZE LONG', short: 'ZAWSZE SHORT' };
  for (const m of ['flip', 'long', 'short']) {
    log(`\n######## Średni wynik netto w R wg SZEROKOŚCI STOPU – ${names[m]}`);
    log('stop'.padEnd(10) + tfs.map(t => t.padStart(8)).join(''));
    for (const key of Object.keys(mat[m])) log(key.padEnd(10) + tfs.map(t => (mat[m][key][t] ? avg(mat[m][key][t]).toFixed(3) : '-').padStart(8)).join(''));
  }
  log('\n######## Komórka użytkownika: SL 9% / TP 21% (netto R; średnia po patternach)  [rzut monetą | zawsze long | zawsze short | liczba sygnałów]');
  for (const tf of tfs) if (userCell[tf]) log(`${tf.padEnd(5)} ${avg(userCell[tf].f).toFixed(3).padStart(7)} | ${avg(userCell[tf].l).toFixed(3).padStart(7)} | ${avg(userCell[tf].s).toFixed(3).padStart(7)} | ${userCell[tf].n}`);
  log(`\n######## Wyniki powyżej szumu (|t| > p99 permutacji i dodatnie netto): ${flagged.length} z ${tfs.length * GROUPS.length} testów (przy 1% fałszywych alarmów spodziewane ~${(tfs.length * GROUPS.length * 0.01).toFixed(1)})`);
  for (const x of flagged) log(`${x.tf} ${x.g} ${x.win} ${x.cell}: nadwyżka ${x.exc.toFixed(3)}R t=${x.t.toFixed(1)} (p99 ${x.p99.toFixed(1)}), netto ${x.net.toFixed(3)}R, n=${x.n}`);
  if (outFile) fs.writeFileSync(outFile, lines.join('\n') + '\n');
  return flagged;
}

module.exports = { cells, gather, evalAll, permMax, resolve, pathOf, cellDist, run, GROUPS, HTF };
if (require.main === module) {
  const [a, b, o] = process.argv.slice(2);
  run(a.split(','), b.split(','), o);
}
