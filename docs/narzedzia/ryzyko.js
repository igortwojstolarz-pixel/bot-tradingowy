/* Ryzykowna strategia z asymetrią: stały limit straty na transakcję, zysk bez limitu (kanał Donchiana + trailing 3 ATR).
 * Część A: rozkład wyników w R na grupach: majors / meme / metale / akcje, z kontrolą losowych wejść (to samo wyjście).
 * Część B: symulacja małego konta (portfel wielu par, ryzyko f% kapitału na transakcję), bootstrap blokowy dziennych zwrotów:
 *          prawdopodobieństwo dojścia do 10 000 USD, wynik medianowy, likwidacje; z dopłatą 50 USD/tydz. i bez.
 * node ryzyko.js [wyniki.txt] */
'use strict';
const fs = require('fs');
const PF = require('./portfolio.js');
const P = require('./patterns.js');
const DAY = 864e5, HOURS = { '4H': 4, '12H': 12, '1D': 24 };
const GROUPS = {
  MAJ: ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'BNBUSDT', 'AVAXUSDT'],
  MEME: ['DOGEUSDT', 'SHIBUSDT', 'FLOKIUSDT', 'PEPEUSDT', 'WIFUSDT', '1000BONKUSDT', 'BOMEUSDT', 'BRETTUSDT', 'POPCATUSDT', 'MOODENGUSDT', 'PNUTUSDT', 'PENGUUSDT', 'FARTCOINUSDT', 'TRUMPUSDT', 'TURBOUSDT', 'MEWUSDT', 'MEMEUSDT', 'PUMPUSDT', 'NEIROCTOUSDT'],
  METAL: ['XAUUSDT', 'XAGUSDT', 'XPTUSDT', 'COPPERUSDT', 'PAXGUSDT'],
  AKCJE: ['TSLAUSDT', 'NVDAUSDT', 'AAPLUSDT', 'MSTRUSDT', 'COINUSDT', 'QQQUSDT', 'SPYUSDT'],
};
const FEE = 0.0012, FUND = 0.0001, TRAIL = 3;

function mulberry(seed) { return function () { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

// wspólne wyjście: trailing od ekstremum po zamknięciach albo kanał N/2; generator wejść podawany z zewnątrz
function genTrades(c, N, entryFn) {
  const A = P.atr(c, 14), M = Math.max(2, Math.round(N / 2)), out = [];
  let pos = null;
  for (let i = Math.max(N, 20); i < c.length - 1; i++) {
    let hiN = -Infinity, loN = Infinity, hiM = -Infinity, loM = Infinity;
    for (let j = i - N; j < i; j++) { if (c[j].h > hiN) hiN = c[j].h; if (c[j].l < loN) loN = c[j].l; }
    for (let j = i - M; j < i; j++) { if (c[j].h > hiM) hiM = c[j].h; if (c[j].l < loM) loM = c[j].l; }
    const b = c[i];
    if (pos) {
      pos.ext = pos.long ? Math.max(pos.ext, b.c) : Math.min(pos.ext, b.c);
      const stopHit = pos.long ? b.c < pos.ext - TRAIL * pos.atr : b.c > pos.ext + TRAIL * pos.atr;
      const chanExit = pos.long ? b.c < loM : b.c > hiM;
      if (stopHit || chanExit) { pos.i1 = i + 1; pos.exit = c[i + 1].o; out.push(pos); pos = null; }
    }
    if (!pos && A[i] > 0) {
      const dir = entryFn(b, hiN, loN);
      if (dir) pos = { long: dir > 0, i0: i + 1, entry: c[i + 1].o, ext: b.c, atr: A[i] };
    }
  }
  if (pos) { pos.i1 = c.length - 1; pos.exit = c[c.length - 1].c; out.push(pos); }
  return out;
}
const breakoutGen = N => c => genTrades(c, N, (b, hi, lo) => b.c > hi ? 1 : b.c < lo ? -1 : 0);
const randomGen = (N, p, seed) => c => { const rng = mulberry(seed + c.length); return genTrades(c, N, () => rng() < p ? (rng() < 0.5 ? 1 : -1) : 0); };

function rOf(tr, barH) {
  const stop = TRAIL * tr.atr / tr.entry, dir = tr.long ? 1 : -1;
  const fund = tr.long ? FUND * ((tr.i1 - tr.i0) * barH / 8) : 0;
  return (dir * (tr.exit / tr.entry - 1) - FEE - fund) / stop;
}

function stats(list) { // list: [{r, t, long}]
  const n = list.length; if (!n) return null;
  const rs = list.map(x => x.r), mean = rs.reduce((a, b) => a + b, 0) / n;
  const wins = rs.filter(x => x > 0), loss = rs.filter(x => x <= 0);
  const bucket = new Map();
  for (const x of list) { const k = Math.floor(x.t / (30 * DAY)); bucket.set(k, (bucket.get(k) || 0) + (x.r - mean)); }
  let ss = 0; for (const v of bucket.values()) ss += v * v;
  const t = mean / (Math.sqrt(ss) / n);
  const sorted = [...rs].sort((a, b) => b - a), top = sorted.slice(0, Math.max(1, Math.round(n * 0.1))).reduce((a, b) => a + b, 0), tot = rs.reduce((a, b) => a + b, 0);
  return { n, mean, t, win: wins.length / n, avgW: wins.length ? wins.reduce((a, b) => a + b, 0) / wins.length : 0, avgL: loss.length ? loss.reduce((a, b) => a + b, 0) / loss.length : 0,
    p3: rs.filter(x => x >= 3).length / n, p5: rs.filter(x => x >= 5).length / n, p10: rs.filter(x => x >= 10).length / n, max: sorted[0], min: sorted[n - 1], topShare: tot > 0 ? top / tot : NaN };
}
const f2 = (x, d = 2) => (Number.isFinite(x) ? x.toFixed(d) : '  –  ');
const pc = (x, d = 0) => (x * 100).toFixed(d) + '%';
function fmt(name, s, pairYears) {
  if (!s) return `${name.padEnd(30)} brak transakcji`;
  return `${name.padEnd(30)} n=${String(s.n).padStart(4)} (${f2(s.n / pairYears, 1)}/parę/rok) trafność ${pc(s.win).padStart(4)} śr.zysk ${f2(s.avgW)}R śr.strata ${f2(s.avgL)}R | oczekiwanie ${f2(s.mean, 3)}R (t ${f2(s.t, 1)}) | ≥3R ${pc(s.p3, 1)} ≥5R ${pc(s.p5, 1)} ≥10R ${pc(s.p10, 1)} | maks ${f2(s.max, 1)}R, min ${f2(s.min, 1)}R | top10% daje ${Number.isFinite(s.topShare) ? pc(s.topShare) : '–'} sumy`;
}

function loadGroup(tf, g) { return PF.loadAll(tf, GROUPS[g]); }
function collect(data, tf, gen) {
  const out = []; let pairYears = 0;
  for (const s of Object.keys(data)) {
    const c = data[s]; pairYears += (c[c.length - 1].t - c[0].t) / (365 * DAY);
    for (const tr of gen(c)) out.push({ r: rOf(tr, HOURS[tf]), t: c[tr.i0].t, long: tr.long, s });
  }
  return { list: out, pairYears };
}

// symulacja portfela (jak PF.simulate), z najgorszą wyceną wewnątrz świecy (likwidacja), generatorem wejść; kapitał znormalizowany do 1
function sim(data, tf, genFor, o) {
  o = Object.assign({ risk: 0.05, G: 5, t0: Date.UTC(2021, 0, 1) }, o);
  const barH = HOURS[tf], syms = Object.keys(data), idx = {}, ev = {}, times = new Set();
  for (const s of syms) {
    const c = data[s]; idx[s] = new Map(c.map((b, i) => [b.t, i]));
    for (const b of c) if (b.t >= o.t0) times.add(b.t);
    for (const tr of genFor(c)) {
      const te = c[tr.i0].t, tx = c[tr.i1].t; if (te < o.t0) continue;
      (ev[te] = ev[te] || { entries: [] }).entries.push({ s, long: tr.long, entry: tr.entry, exit: tr.exit, atr: tr.atr, tx });
    }
  }
  const grid = [...times].sort((a, b) => a - b);
  let cash = 1, open = [], prevEq = 1, liq = 0; const last = {}; const dayRet = new Map();
  const px = (s, t, f) => { const i = idx[s].get(t); return i === undefined ? last[s] : data[s][i][f]; };
  const unreal = (t, f) => open.reduce((a, p) => a + p.notional * p.dir * (px(p.s, t, f) / p.entry - 1), 0);
  const adverse = t => open.reduce((a, p) => a + p.notional * p.dir * (px(p.s, t, p.dir > 0 ? 'l' : 'h') / p.entry - 1), 0);
  for (const t of grid) {
    const e = ev[t];
    for (const p of open.filter(p => p.tx === t)) cash += p.notional * p.dir * (p.exitPrice / p.entry - 1) - p.notional * FEE / 2;
    open = open.filter(p => p.tx > t);
    if (e) for (const en of e.entries) {
      const E = cash + unreal(t, 'o'); if (E <= 0) continue;
      let notional = E * o.risk / (TRAIL * en.atr / en.entry);
      const gross = open.reduce((a, p) => a + p.notional, 0);
      notional = Math.min(notional, E * o.G - gross);
      if (notional < E * 0.005) continue;
      cash -= notional * FEE / 2;
      open.push({ s: en.s, dir: en.long ? 1 : -1, entry: en.entry, notional, tx: en.tx, exitPrice: en.exit });
    }
    for (const s of syms) { const i = idx[s].get(t); if (i !== undefined) last[s] = data[s][i].c; }
    let ret;
    if (cash + adverse(t) <= 0) { // likwidacja: konto zerowane, od następnej świecy nowe konto o tej samej skali
      ret = -1; liq++; cash = 1; open = []; prevEq = 1;
    } else {
      for (const p of open) cash -= p.notional * FUND * (barH / 8) * (p.dir > 0 ? 1 : 0);
      const eq = cash + unreal(t, 'c'); ret = eq / prevEq - 1; prevEq = Math.max(eq, 1e-9);
      if (prevEq !== eq) { /* kapitał praktycznie zerowy */ }
    }
    const d = Math.floor(t / DAY); dayRet.set(d, ((dayRet.get(d) ?? 1)) * (1 + ret));
  }
  const keys = [...dayRet.keys()].sort((a, b) => a - b);
  const rets = keys.map(k => dayRet.get(k) - 1);
  return { rets, liq, days: keys.length };
}

function mc(rets, X, dep, years, nPaths, block, seed) {
  const rng = mulberry(seed), n = rets.length, days = Math.round(365 * years), target = 10000;
  let hit = 0, end10 = 0, loss = 0, finals = [], liqPaths = 0;
  for (let p = 0; p < nPaths; p++) {
    let eq = X, dpd = X, touched = false, liq = false, k = 0;
    while (k < days) {
      const s = Math.floor(rng() * (n - block));
      for (let j = 0; j < block && k < days; j++, k++) {
        if (k > 0 && k % 7 === 0) { eq += dep; dpd += dep; }
        const r = rets[s + j]; if (r <= -1) liq = true;
        eq = Math.max(0, eq * (1 + r));
        if (eq >= target) touched = true;
      }
    }
    if (touched) hit++; if (eq >= target) end10++; if (eq < dpd) loss++; if (liq) liqPaths++;
    finals.push(eq);
  }
  finals.sort((a, b) => a - b);
  return { touch: hit / nPaths, end10: end10 / nPaths, below: loss / nPaths, med: finals[Math.floor(nPaths / 2)], p10: finals[Math.floor(nPaths * 0.1)], p90: finals[Math.floor(nPaths * 0.9)], liq: liqPaths / nPaths };
}

function main(outFile) {
  const L = []; const log = x => { L.push(x); console.log(x); };
  log('RYZYKOWNA STRATEGIA Z ASYMETRIĄ: wybicie kanału N świec, wyjście trailing 3 ATR od ekstremum lub kanał N/2; R = ryzyko = początkowy stop 3 ATR');
  log(`opłata 0,12% w obie strony, funding longów 0,01%/8 h (shorty bez), wejście na otwarciu następnej świecy; dane Bitget perpy USDT; błąd przeżywalności: tylko kontrakty dziś notowane\n`);
  log('=== CZĘŚĆ A: rozkład wyników na transakcję (w R) ===');
  for (const tf of ['1D', '12H']) for (const N of [20, 55]) {
    log(`\n--- ${tf}, N=${N} ---`);
    for (const g of Object.keys(GROUPS)) {
      const data = loadGroup(tf, g); if (!Object.keys(data).length) continue;
      const a = collect(data, tf, breakoutGen(N));
      log(fmt(`${g} (${Object.keys(data).length} par) wybicia`, stats(a.list), a.pairYears));
      log(fmt(`  tylko long`, stats(a.list.filter(x => x.long)), a.pairYears));
      log(fmt(`  tylko short`, stats(a.list.filter(x => !x.long)), a.pairYears));
      // kontrola: losowe wejścia, to samo wyjście, 8 ziaren
      const p = tf === '1D' ? 0.03 : 0.015; let ms = [], ns = [];
      for (let sd = 1; sd <= 8; sd++) { const r = stats(collect(data, tf, randomGen(N, p, sd * 1000)).list); if (r) { ms.push(r.mean); ns.push(r.n); } }
      const mm = ms.reduce((x, y) => x + y, 0) / ms.length, sdv = Math.sqrt(ms.reduce((x, y) => x + (y - mm) ** 2, 0) / (ms.length - 1));
      log(`  kontrola: losowe wejścia (8 prób, śr. n=${Math.round(ns.reduce((x, y) => x + y, 0) / ns.length)}) oczekiwanie ${f2(mm, 3)}R ± ${f2(sdv, 3)}`);
    }
  }
  log('\n=== CZĘŚĆ B: małe konto, portfel wielu par, bootstrap blokowy (blok 30 dni, 4000 ścieżek), cel 10 000 USD ===');
  log('„dotyka”: kiedykolwiek w horyzoncie ≥ 10 000; „na końcu”: kapitał ≥ 10 000 na końcu; „poniżej wpłat”: koniec niższy niż suma wpłat; „likw.”: ścieżka z dniem likwidacji (najgorszy kurs wewnątrz świecy ≤ −100% kapitału)');
  const setups = [['1D', 20], ['12H', 20]];
  const univ = [['MAJ+MEME', [...GROUPS.MAJ, ...GROUPS.MEME]], ['MEME', GROUPS.MEME], ['MAJ', GROUPS.MAJ]];
  for (const [tf, N] of setups) for (const [uname, list] of univ) {
    const data = PF.loadAll(tf, list);
    log(`\n--- ${tf}, N=${N}, uniwersum ${uname} (${Object.keys(data).length} par), limit ekspozycji 5× kapitał ---`);
    for (const f of [0.02, 0.05, 0.10, 0.20]) {
      const a = sim(data, tf, breakoutGen(N), { risk: f });
      const mean = a.rets.reduce((x, y) => x + y, 0) / a.rets.length;
      const rnd = [1, 2, 3].map(sd => sim(data, tf, randomGen(N, tf === '1D' ? 0.03 : 0.015, sd * 7919), { risk: f }));
      const line = (lab, rets, X, dep, yrs) => { const m = mc(rets, X, dep, yrs, 4000, 30, 42); return `${lab} X=${X} wpłata ${dep}/tydz ${yrs}l: dotyka ${pc(m.touch, 1).padStart(6)} na końcu ${pc(m.end10, 1).padStart(6)} poniżej wpłat ${pc(m.below).padStart(4)} mediana ${Math.round(m.med)} [p10 ${Math.round(m.p10)} .. p90 ${Math.round(m.p90)}] likw. ${pc(m.liq)}`; };
      log(`ryzyko ${pc(f)} na transakcję: dzienna śr. ${pc(mean, 2)}, dni z likwidacją ${a.liq}/${a.days}`);
      for (const [X, dep, yrs] of [[200, 0, 3], [100, 50, 1], [100, 50, 3]]) {
        log('   wybicia   ' + line('', a.rets, X, dep, yrs));
        // kontrola losowa: średnia z 3 ziaren
        const ms = rnd.map(r => mc(r.rets, X, dep, yrs, 2000, 30, 43));
        const av = k => ms.reduce((x, y) => x + y[k], 0) / ms.length;
        log(`   losowo    X=${X} wpłata ${dep}/tydz ${yrs}l: dotyka ${pc(av('touch'), 1).padStart(6)} na końcu ${pc(av('end10'), 1).padStart(6)} poniżej wpłat ${pc(av('below')).padStart(4)} mediana ${Math.round(ms.map(m => m.med).sort((x, y) => x - y)[1])}`);
      }
    }
  }
  if (outFile) fs.writeFileSync(outFile, L.join('\n') + '\n');
}
if (require.main === module) main(process.argv[2]);
module.exports = { sim, breakoutGen, randomGen, loadGroup, GROUPS, mc };
