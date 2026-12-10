/* Loteria z wysokim R: wąski stop (stały % ceny), cel 10R i 20R, wejście na otwarciu następnej świecy po sygnale.
 * Pytanie: czy jakikolwiek sygnał podnosi szansę dojścia do celu ponad losowe wejście, po opłacie 0,12% (w R: 0,12%/stop)?
 * Dźwignia: majors i metale 50× (stop musi mieścić się przed likwidacją ≈ 1/L − 0,5%), memy 10×.
 * Część B: symulacja konta 200 USD na wynikach losowych wejść (marża 5 USD, ryzyko 5 USD, ułamek kapitału).
 * node hit20.js [wyniki.txt] */
'use strict';
const fs = require('fs');
const B = require('./backtest.js');
const P = require('./patterns.js');
const DAY = 864e5, FEE = 0.0012, H = 1000;
const CLASSES = {
  MAJ: { syms: ['BTCUSDT', 'ETHUSDT', 'SOLUSDT'], tfs: ['15m', '1H', '4H'], stops: [0.003, 0.006, 0.01, 0.015], lev: 50 },
  MAJ2: { syms: ['XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT'], tfs: ['15m', '1H', '4H'], stops: [0.003, 0.006, 0.01, 0.015], lev: 50 },
  METAL: { syms: ['PAXGUSDT', 'XAUUSDT', 'XAGUSDT'], tfs: ['15m', '1H', '4H'], stops: [0.003, 0.006, 0.01, 0.015], lev: 50 },
  MEME: { syms: ['PEPEUSDT', 'WIFUSDT', '1000BONKUSDT', 'FARTCOINUSDT', 'SHIBUSDT', 'FLOKIUSDT'], tfs: ['1H'], stops: [0.01, 0.02, 0.04, 0.08], lev: 10 },
};
const KS = [10, 20];
const CONDS = ['ALL', 'TREND', 'CONTRA', 'BRK', 'BRK_INV', 'BIG', 'BIG_FADE', 'VOL', 'VOL_FADE', 'SQZ_BRK', 'SQZ_INV'];

function mulberry(seed) { return function () { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

// wyniki wejścia (long d=1 / short d=-1) dla każdej świecy sygnałowej: R10, R20 po opłacie oraz flagi trafienia celu
function outcomes(c, s, d) {
  const n = c.length, feeR = FEE / s;
  const R10 = new Float32Array(n).fill(NaN), R20 = new Float32Array(n).fill(NaN), h10 = new Uint8Array(n), h20 = new Uint8Array(n);
  for (let i = 0; i < n - 1; i++) {
    const entry = c[i + 1].o, stop = entry * (1 - d * s), t10 = entry * (1 + d * 10 * s), t20 = entry * (1 + d * 20 * s);
    let r10 = NaN, r20 = NaN, f10 = 0, f20 = 0, last = Math.min(n - 1, i + H);
    for (let j = i + 1; j <= last; j++) {
      const b = c[j];
      const hitStop = d > 0 ? b.l <= stop : b.h >= stop;
      if (hitStop) {
        const px = d > 0 ? Math.min(b.o, stop) : Math.max(b.o, stop), r = d * (px / entry - 1) / s - feeR;
        if (r10 !== r10) r10 = r; if (r20 !== r20) r20 = r; break;
      }
      if (r10 !== r10 && (d > 0 ? b.h >= t10 : b.l <= t10)) { r10 = 10 - feeR; f10 = 1; }
      if (d > 0 ? b.h >= t20 : b.l <= t20) { r20 = 20 - feeR; f20 = 1; if (r10 !== r10) { r10 = 10 - feeR; f10 = 1; } break; }
      if (r10 === r10 && r20 === r20) break;
    }
    const mtm = d * (c[last].c / entry - 1) / s - feeR;
    if (r10 !== r10) r10 = mtm; if (r20 !== r20) r20 = mtm;
    R10[i] = r10; R20[i] = r20; h10[i] = f10; h20[i] = f20;
  }
  return { R10, R20, h10, h20 };
}

function condDirs(c) {
  const n = c.length, A = P.atr(c, 14), A100 = P.atr(c, 100), E = P.ema(c.map(b => b.c), 200), V = P.sma(c.map(b => b.v), 20);
  const D = {}; for (const k of CONDS) D[k] = new Int8Array(n);
  for (let i = 220; i < n - 1; i++) {
    const b = c[i]; let hi = -Infinity, lo = Infinity;
    for (let j = i - 20; j < i; j++) { if (c[j].h > hi) hi = c[j].h; if (c[j].l < lo) lo = c[j].l; }
    const brk = b.c > hi ? 1 : b.c < lo ? -1 : 0, tr = b.c > E[i] ? 1 : -1, body = b.c - b.o, bigSign = Math.abs(body) >= 2 * A[i] ? Math.sign(body) : 0;
    const volSign = V[i] > 0 && b.v >= 3 * V[i] ? Math.sign(body) : 0, sq = A[i] / A100[i] <= 0.6;
    D.TREND[i] = tr; D.CONTRA[i] = -tr; D.BRK[i] = brk; D.BRK_INV[i] = -brk; D.BIG[i] = bigSign; D.BIG_FADE[i] = -bigSign;
    D.VOL[i] = volSign; D.VOL_FADE[i] = -volSign; D.SQZ_BRK[i] = sq ? brk : 0; D.SQZ_INV[i] = sq ? -brk : 0;
  }
  return D;
}

class Acc { // średnia z odpornym na klastry (miesiące) błędem standardowym
  constructor() { this.n = 0; this.s = 0; this.h = 0; this.m = new Map(); }
  add(r, hit, t) { this.n++; this.s += r; this.h += hit; const k = Math.floor(t / (30 * DAY)); const x = this.m.get(k) || [0, 0]; x[0] += r; x[1]++; this.m.set(k, x); }
  mean() { return this.n ? this.s / this.n : NaN; }
  se() { const mu = this.mean(); let ss = 0; for (const [S, c] of this.m.values()) { const d = S - mu * c; ss += d * d; } return Math.sqrt(ss) / this.n; }
}

const pc = (x, d = 1) => (x * 100).toFixed(d) + '%';
const f2 = (x, d = 2) => Number.isFinite(x) ? x.toFixed(d) : '–';

function runAll(L) {
  const res = {}; // res[cls][tf][cond][s][k] = Acc
  const emp = {}; // empiryczne wyniki R losowych wejść do symulacji konta: emp[cls][tf][s][k] = Float32 list
  for (const [cn, cl] of Object.entries(CLASSES)) {
    res[cn] = {}; emp[cn] = {};
    for (const tf of cl.tfs) {
      res[cn][tf] = {}; emp[cn][tf] = {};
      for (const k of CONDS) { res[cn][tf][k] = {}; for (const s of cl.stops) res[cn][tf][k][s] = { 10: new Acc(), 20: new Acc() }; }
      for (const s of cl.stops) emp[cn][tf][s] = { 10: [], 20: [] };
      for (const sym of cl.syms) {
        const f = `data/${sym}_${tf}.csv`; if (!fs.existsSync(f)) continue;
        const c = B.loadCsv(f).filter(b => b.h > b.l); if (c.length < 500) continue;
        const D = condDirs(c);
        for (const s of cl.stops) {
          const O = { 1: outcomes(c, s, 1), '-1': outcomes(c, s, -1) };
          for (let i = 220; i < c.length - 1; i++) {
            const t = c[i].t;
            for (const cond of CONDS) {
              const dirs = cond === 'ALL' ? [1, -1] : D[cond][i] ? [D[cond][i]] : [];
              for (const d of dirs) {
                const o = O[d], a = res[cn][tf][cond][s];
                a[10].add(o.R10[i], o.h10[i], t); a[20].add(o.R20[i], o.h20[i], t);
                if (cond === 'ALL' && (i % 7 === 0)) { emp[cn][tf][s][10].push(o.R10[i]); emp[cn][tf][s][20].push(o.R20[i]); }
              }
            }
          }
        }
        L(`  ${cn} ${tf} ${sym}: ${c.length} świec`);
      }
    }
  }
  return { res, emp };
}

function mcAccount(Rs, scheme, equity0, tradesPerYear, years, nPaths, seed) {
  const rng = mulberry(seed), N = Math.round(tradesPerYear * years), n = Rs.length; let touch = 0, ruin = 0, below = 0; const fin = [];
  for (let p = 0; p < nPaths; p++) {
    let eq = equity0, touched = false, dead = false;
    for (let k = 0; k < N; k++) {
      if (eq < 5) { dead = true; break; }
      const r = Rs[Math.floor(rng() * n)];
      const risk = scheme.kind === 'fixed' ? Math.min(scheme.risk, eq) : Math.min(eq, scheme.f * eq);
      eq = Math.max(0, eq + r * risk);
      if (eq >= 10000) { touched = true; break; }
    }
    if (touched) touch++; if (dead || eq < 5) ruin++; if (eq < equity0) below++; fin.push(eq);
  }
  fin.sort((a, b) => a - b);
  return { touch: touch / nPaths, ruin: ruin / nPaths, below: below / nPaths, med: fin[Math.floor(nPaths / 2)] };
}

function main(outFile) {
  const lines = []; const L = x => { lines.push(x); console.log(x); };
  L('LOTERIA Z WYSOKIM R: wąski stały stop (% ceny), cel 10R i 20R, wejście na otwarciu następnej świecy, opłata 0,12% (w R = 0,12% / stop), stop pierwszy przy remisie, luki wypełniane po cenie otwarcia');
  L('dźwignia: majors i metale 50× (stop musi być przed likwidacją ≈ 1/L − 0,5% ≈ 1,5%), memy 10× (stop do ok. 9,5%); nierozstrzygnięte po 1000 świecach liczone po cenie rynkowej\n');
  const { res, emp } = runAll(L);
  L('\n=== 1. WYNIK LOSOWEGO WEJŚCIA (obie strony, każda świeca): trafność celu vs próg zwrotu po opłacie ===');
  L('p_zero = 1/(k+1) to trafność, przy której wynik = 0 bez opłat; p_próg = (1+opłata_R)/(k+1); średnie R po opłacie');
  for (const [cn, cl] of Object.entries(CLASSES)) for (const tf of cl.tfs) for (const s of cl.stops) for (const k of KS) {
    const a = res[cn][tf].ALL[s][k], p = a.h / a.n, feeR = FEE / s;
    L(`${cn.padEnd(5)} ${tf.padEnd(3)} stop ${pc(s, 1).padStart(5)} cel ${k}R (ruch ${pc(s * k, 0).padStart(4)}): n=${String(a.n).padStart(7)} trafność ${pc(p, 2).padStart(6)} (zero ${pc(1 / (k + 1), 2)}, próg ${pc((1 + feeR) / (k + 1), 2)}) opłata ${f2(feeR)}R, średnie R ${f2(a.mean(), 3).padStart(7)} (t ${f2(a.mean() / a.se(), 1)})`);
  }
  L('\n=== 2. SYGNAŁY vs LOSOWE WEJŚCIE (to samo uniwersum, interwał, stop, cel): różnica średniego R, t odporne na klastry (miesiące) ===');
  const rows = []; let ntests = 0;
  for (const [cn, cl] of Object.entries(CLASSES)) for (const tf of cl.tfs) for (const cond of CONDS.slice(1)) for (const s of cl.stops) for (const k of KS) {
    const a = res[cn][tf][cond][s][k], b = res[cn][tf].ALL[s][k]; if (a.n < 200) continue; ntests++;
    const diff = a.mean() - b.mean(), se = Math.sqrt(a.se() ** 2 + b.se() ** 2), t = diff / se;
    rows.push({ cn, tf, cond, s, k, n: a.n, p: a.h / a.n, pb: b.h / b.n, diff, t, mean: a.mean() });
  }
  const big = rows.filter(r => Math.abs(r.t) >= 3).sort((x, y) => Math.abs(y.t) - Math.abs(x.t));
  L(`testów: ${ntests}; |t|≥3: ${big.length} (przypadkiem ok. ${(ntests * 0.0027).toFixed(1)}), |t|≥4: ${rows.filter(r => Math.abs(r.t) >= 4).length} (przypadkiem ok. ${(ntests * 0.00006).toFixed(2)}); próg Bonferroniego ok. |t| 4,3`);
  for (const r of big.slice(0, 40)) L(`  ${r.cn.padEnd(5)} ${r.tf.padEnd(3)} ${r.cond.padEnd(8)} stop ${pc(r.s, 1).padStart(5)} cel ${r.k}R: n=${String(r.n).padStart(6)} trafność ${pc(r.p, 2)} vs losowo ${pc(r.pb, 2)}; średnie R ${f2(r.mean, 3)}, różnica ${f2(r.diff, 3)}R (t ${f2(r.t, 1)})`);
  L('\nNajlepsze po netto średnim R (z każdej klasy, n ≥ 500), z t względem losowego wejścia:');
  for (const cn of Object.keys(CLASSES)) {
    const top = rows.filter(r => r.cn === cn && r.n >= 500).sort((x, y) => y.mean - x.mean).slice(0, 4);
    for (const r of top) L(`  ${cn.padEnd(5)} ${r.tf.padEnd(3)} ${r.cond.padEnd(8)} stop ${pc(r.s, 1).padStart(5)} cel ${r.k}R: n=${r.n} trafność ${pc(r.p, 2)} śr. R ${f2(r.mean, 3)} (t vs los ${f2(r.t, 1)})`);
  }
  L('\n=== 3. POTWIERDZENIE: ta sama konfiguracja na innych parach (MAJ → MAJ2) ===');
  for (const r of big.filter(r => r.cn === 'MAJ').slice(0, 15)) {
    const a = res.MAJ2[r.tf][r.cond][r.s][r.k], b = res.MAJ2[r.tf].ALL[r.s][r.k];
    const diff = a.mean() - b.mean(), t = diff / Math.sqrt(a.se() ** 2 + b.se() ** 2);
    L(`  ${r.tf} ${r.cond} stop ${pc(r.s, 1)} cel ${r.k}R: odkrycie różnica ${f2(r.diff, 3)}R (t ${f2(r.t, 1)}) → potwierdzenie ${f2(diff, 3)}R (t ${f2(t, 1)}, n=${a.n})`);
  }
  L('\n=== 4. KONTO 200 USD, 3 LATA, 1 TRANSAKCJA DZIENNIE, wejścia losowe (wyniki R z danych) ===');
  L('„dotyka 10 tys.” = kiedykolwiek ≥ 10 000; „zniszczone” = kapitał < 5 USD (minimalne zlecenie); „poniżej startu” na końcu; granica teoretyczna dla gry bez przewagi: 200/10000 = 2%');
  const cases = [['MAJ', '1H', 0.01, 20], ['MAJ', '1H', 0.015, 20], ['MAJ', '4H', 0.015, 20], ['METAL', '1H', 0.01, 20], ['MEME', '1H', 0.04, 20], ['MEME', '1H', 0.08, 10], ['MAJ', '1H', 0.01, 10]];
  const schemes = [{ name: 'stała marża 5 USD (ryzyko = 5·L·stop)', kind: 'margin' }, { name: 'stałe ryzyko 5 USD', kind: 'fixed', risk: 5 }, { name: 'ryzyko 2,5% kapitału', kind: 'frac', f: 0.025 }, { name: 'ryzyko 10% kapitału', kind: 'frac', f: 0.10 }, { name: 'ryzyko 25% kapitału', kind: 'frac', f: 0.25 }];
  for (const [cn, tf, s, k] of cases) {
    const Rs = emp[cn][tf][s][k]; if (!Rs || !Rs.length) continue; const lev = CLASSES[cn].lev, p = Rs.filter(x => x > 0).length / Rs.length;
    L(`\n${cn} ${tf}, stop ${pc(s, 1)}, cel ${k}R, dźwignia ${lev}×, trafność ${pc(p, 2)}, średnie R ${f2(Rs.reduce((a, b) => a + b, 0) / Rs.length, 3)}, próbka ${Rs.length}`);
    for (const sc of schemes) {
      const scheme = sc.kind === 'margin' ? { kind: 'fixed', risk: Math.min(5 * lev * s, 1e9) } : sc;
      const m = mcAccount(Rs, scheme, 200, 365, 3, 6000, 11);
      L(`   ${sc.name.padEnd(40)} dotyka 10 tys. ${pc(m.touch, 1).padStart(6)} | zniszczone ${pc(m.ruin, 0).padStart(4)} | poniżej startu ${pc(m.below, 0).padStart(4)} | mediana końcowa ${Math.round(m.med)}${sc.kind === 'margin' ? ` (ryzyko ${f2(5 * lev * s)} USD na transakcję)` : ''}`);
    }
  }
  if (outFile) fs.writeFileSync(outFile, lines.join('\n') + '\n');
}
if (require.main === module) main(process.argv[2]);
module.exports = { outcomes, CLASSES, FEE };
