/* Złoto: prawdziwa strategia trendowa z kroczącym stopem (bez sztywnego celu), transakcje po kolei, jedna pozycja naraz.
 * Wejście: wybicie kanału N świec (zamknięcie ponad najwyższym high z N poprzednich / poniżej najniższego low) → otwarcie następnej świecy.
 * Stop: m·ATR(14) od wejścia (to jest 1R), potem podciągany: najwyższy high od wejścia − m·ATR (long), symetrycznie short. Stop pierwszy, luka = cena otwarcia.
 * Koszt: opłata 0,12% + poślizg 0,03% na stronę, przeliczony na R przez % odległości stopu. Kontrola: losowe wejścia (ten sam wyjście), BTC/ETH/SOL/XAG.
 * Okna: NOWA próba 2022-04..2024-06 (wcześniej niewidziana), STARA 2024-07.., konto 200 USD w oknach rocznych.
 * node goldtrail.js [wyniki.txt] */
'use strict';
const fs = require('fs');
const path = require('path');
const P = require('./patterns.js');
const G = require('./gold.js');
const DAY = 864e5, FEE = 0.0012, SLIP = 0.0003;
const T = s => Date.parse(s + 'T00:00:00Z');
const NOWA = [T('2022-04-08'), T('2024-07-01')], STARA = [T('2024-07-01'), T('2100-01-01')], ALL = [T('2000-01-01'), T('2100-01-01')];
const f2 = (x, d = 2) => Number.isFinite(x) ? (x >= 0 ? '+' : '') + x.toFixed(d) : '–';
const pc = (x, d = 0) => Number.isFinite(x) ? (x * 100).toFixed(d) + '%' : '–';
const out = []; const log = (...a) => { const s = a.join(' '); out.push(s); console.log(s); };
function mulberry(seed) { return function () { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

// symulacja transakcji kolejno; dirAt(i) zwraca kierunek sygnału (0 = brak)
function trades(c, A, dirAt, m, t0, t1, only) {
  const tr = []; let i = 120;
  while (i < c.length - 1) {
    if (c[i].t < t0) { i++; continue; } if (c[i].t >= t1) break;
    let d = dirAt(i); if (!d || (only && d !== only) || !(A[i] > 0)) { i++; continue; }
    const entry = c[i + 1].o, risk = m * A[i], stop0 = entry - d * risk; let trail = stop0, ext = entry, j = i + 1, exit = NaN, reason = 'dane';
    for (; j < c.length; j++) {
      const b = c[j];
      if (d > 0 ? b.l <= trail : b.h >= trail) { exit = d > 0 ? Math.min(b.o, trail) : Math.max(b.o, trail); reason = 'stop'; break; }
      ext = d > 0 ? Math.max(ext, b.h) : Math.min(ext, b.l);
      const nt = d > 0 ? ext - m * A[j] : ext + m * A[j]; if (d > 0 ? nt > trail : nt < trail) trail = nt;
    }
    if (reason === 'dane') { exit = c[c.length - 1].c; j = c.length - 1; }
    const rGross = d * (exit - entry) / risk, costR = (FEE + 2 * SLIP) * entry / risk;
    tr.push({ i, t: c[i].t, d, r: rGross - costR, bars: j - i, stopPct: risk / entry, open: reason === 'dane' });
    i = j + 1;
  }
  return tr;
}

function summ(tr) {
  const n = tr.length; if (!n) return { n: 0 };
  const rs = tr.map(x => x.r), mu = rs.reduce((a, b) => a + b, 0) / n, sd = Math.sqrt(rs.reduce((a, b) => a + (b - mu) ** 2, 0) / Math.max(1, n - 1));
  const w = rs.filter(x => x > 0), l = rs.filter(x => x <= 0);
  const sorted = rs.slice().sort((a, b) => b - a), top = sorted.slice(0, Math.max(1, Math.round(n * 0.1))).reduce((a, b) => a + b, 0), tot = rs.reduce((a, b) => a + b, 0);
  return { n, mu, t: sd > 0 ? mu / (sd / Math.sqrt(n)) : NaN, win: w.length / n, aw: w.length ? w.reduce((a, b) => a + b, 0) / w.length : 0, al: l.length ? l.reduce((a, b) => a + b, 0) / l.length : 0, max: sorted[0], ge5: rs.filter(x => x >= 5).length / n, top10: tot > 0 ? top / tot : NaN, dur: tr.reduce((a, b) => a + b.bars, 0) / n / 6, stopPct: tr.reduce((a, b) => a + b.stopPct, 0) / n };
}
const line = (lab, s) => s.n ? `    ${lab.padEnd(26)} n ${String(s.n).padStart(3)}  R/trans ${f2(s.mu)} (t ${f2(s.t, 1)})  wygr ${pc(s.win)}  śr.wygr ${f2(s.aw, 1)} śr.strata ${f2(s.al, 1)}  maks ${f2(s.max, 1)}  ≥5R ${pc(s.ge5)}  10% najlepszych = ${pc(s.top10)} zysku  czas ${s.dur.toFixed(1)} dnia  stop ${pc(s.stopPct, 2)}` : `    ${lab.padEnd(26)} brak transakcji`;

function ctxOf(file, from) {
  let c = G.clean(G.load(file)).c; if (from) c = c.filter(b => b.t >= from);
  const A = P.atr(c, 14), n = c.length, cl = c;
  const brk = {}; for (const N of [20, 55, 100]) { const a = new Int8Array(n); for (let i = N + 1; i < n - 1; i++) { let hi = -Infinity, lo = Infinity; for (let j = i - N; j < i; j++) { if (c[j].h > hi) hi = c[j].h; if (c[j].l < lo) lo = c[j].l; } a[i] = c[i].c > hi ? 1 : c[i].c < lo ? -1 : 0; } brk[N] = a; }
  return { c, A, brk };
}

function main(outFile) {
  const SETS = [['PAXG spot', 'data/SPOT_PAXGUSDT_4h.csv', 0], ['XAUT spot', 'data/SPOT_XAUTUSDT_4h.csv', 0], ['XAU perp', 'data/XAUUSDT_4H.csv', 0], ['XAG perp', 'data/XAGUSDT_4H.csv', 0],
    ['BTC (kontrola)', 'data/BTCUSDT_4H.csv', T('2022-04-08')], ['ETH (kontrola)', 'data/ETHUSDT_4H.csv', T('2022-04-08')], ['SOL (kontrola)', 'data/SOLUSDT_4H.csv', T('2022-04-08')]];
  log('# Złoto: trend z kroczącym stopem, transakcje po kolei — ' + new Date().toISOString().slice(0, 10));
  const store = {};
  for (const [nm, f, from] of SETS) {
    if (!fs.existsSync(path.resolve(__dirname, f))) continue; const X = ctxOf(f, from); store[nm] = X;
    log(`\n### ${nm}: ${X.c.length} świec 4H, ${new Date(X.c[0].t).toISOString().slice(0, 10)} .. ${new Date(X.c[X.c.length - 1].t).toISOString().slice(0, 10)}`);
    for (const m of [3, 5]) for (const N of [20, 55, 100]) {
      log(`  wybicie ${N}, stop kroczący ${m} ATR (1R = ${m} ATR):`);
      for (const [pn, [a, b]] of Object.entries({ NOWA: NOWA, STARA: STARA, WSZYSTKO: ALL })) {
        const tr = trades(X.c, X.A, i => X.brk[N][i], m, a, b);
        if (nm.startsWith('PAXG spot') || pn === 'WSZYSTKO') log(line(pn + ' (long+short)', summ(tr)));
        if (nm.startsWith('PAXG spot')) { log(line(pn + ' tylko long', summ(trades(X.c, X.A, i => X.brk[N][i], m, a, b, 1)))); log(line(pn + ' tylko short', summ(trades(X.c, X.A, i => X.brk[N][i], m, a, b, -1)))); }
      }
    }
    // kontrola: losowe wejścia z tym samym wyjściem (3 ATR), wiele ziaren, wejście gdy płasko co ~ 1/20 świec
    const m = 3, rs = []; for (let seed = 1; seed <= 20; seed++) { const rng = mulberry(seed); const tr = trades(X.c, X.A, () => (rng() < 0.05 ? (rng() < 0.5 ? 1 : -1) : 0), m, ALL[0], ALL[1]); rs.push(summ(tr)); }
    const avg = k => rs.reduce((a, b) => a + (b[k] || 0), 0) / rs.length;
    log(`  KONTROLA losowe wejścia, stop 3 ATR (średnia z 20 ziaren): n ${avg('n').toFixed(0)}  R/trans ${f2(avg('mu'))}  wygr ${pc(avg('win'))}  maks ${f2(avg('max'), 1)}`);
  }
  // konto 200 USD, okna 1-roczne, PAXG spot, reguła główna: wybicie 55, stop 3 ATR; wariant 20/3 i 100/3; lista transakcji z pełnego przebiegu, wybór po czasie wejścia
  log('\n### Konto 200 USD (PAXG spot), okna 1-roczne co 14 dni, ułamek kapitału ryzykowany na transakcję (1R = odległość stopu); transakcje wg czasu wejścia');
  const X = store['PAXG spot'], wins = []; for (let t = X.c[130].t; t + 365 * DAY <= X.c[X.c.length - 1].t; t += 14 * DAY) wins.push(t);
  for (const [N, m] of [[20, 3], [55, 3], [100, 3], [55, 5]]) {
    const tr = trades(X.c, X.A, i => X.brk[N][i], m, ALL[0], ALL[1]);
    const cells = [0.025, 0.05, 0.1, 0.2].map(rk => {
      const ends = [], touch = [], low = [];
      for (const t of wins) { let eq = 200, tc = false; for (const x of tr) { if (x.t < t || x.t >= t + 365 * DAY) continue; // 1R jako ułamek kapitału: pozycja = rk·eq/stop%, wymagana dźwignia = rk/stop%
        const lev = rk / x.stopPct; eq += eq * rk * x.r; if (eq < 1) { eq = 0; break; } if (eq >= 10000) tc = true; } ends.push(eq); touch.push(tc); }
      ends.sort((a, b) => a - b); const q = p => ends[Math.min(ends.length - 1, Math.floor(p * ends.length))];
      return `ryz ${pc(rk, 1)}: mediana ${q(0.5).toFixed(0)} [10%:${q(0.1).toFixed(0)} 90%:${q(0.9).toFixed(0)}] dotyk10k ${pc(touch.filter(Boolean).length / touch.length)} poniżej200 ${pc(ends.filter(e => e < 200).length / ends.length)} spalone ${pc(ends.filter(e => e < 20).length / ends.length)}`;
    });
    const s = summ(tr); const lev = [0.025, 0.05, 0.1, 0.2].map(rk => (rk / s.stopPct).toFixed(1) + '×').join('/');
    log(`  wybicie ${N}, ${m} ATR: n ${tr.length} (${(tr.length / 4.67).toFixed(0)}/rok) R/trans ${f2(s.mu)}  śr. stop ${pc(s.stopPct, 2)} → dźwignia potrzebna przy ryzyku 2,5/5/10/20% = ${lev}`);
    for (const cell of cells) log('     ' + cell);
  }
  fs.writeFileSync(outFile || 'results_goldtrail.txt', out.join('\n') + '\n');
}
if (require.main === module) main(process.argv[2]);
