/* Złoto: czy trend daje przewagę po kosztach? Świece 4H, wejście na otwarciu następnej świecy po sygnale z zamknięcia.
 * Instrumenty: PAXG spot (od 2022-04, nowa próba 2022-04..2024-06, wcześniej niewidziana), perpy PAXG/XAUT/XAU 2024-26, kontrola BTC/ETH/SOL.
 * Sygnały tylko z przeszłości: EMA50/100/200, momentum 30/60/120 świec, wybicie 20/55 + losowy kierunek i same long / same short.
 * Wyjście: stop s% (0,7/1/1,5/2), cel k·R (2/3/5/10/20); stop pierwszy przy remisie; luka = cena otwarcia; koszt = opłata 0,12% + poślizg/stronę.
 * Wynik wartości dodanej = R sygnału − R losowego kierunku z tej samej świecy (para), błąd odporny na klastry miesięczne.
 * node gold.js [wyniki.txt] */
'use strict';
const fs = require('fs');
const path = require('path');
const P = require('./patterns.js');
const DAY = 864e5, FEE = 0.0012, H = 400, BAR = 4 * 3600e3;
const KS = [2, 3, 5, 10, 20], SS = [0.007, 0.01, 0.015, 0.02];
const SLIP = 0.0003; // poślizg na stronę (wejście i wyjście), wariant główny

function load(f) { return fs.readFileSync(path.resolve(__dirname, f), 'utf8').trim().split('\n').slice(1).map(l => { const p = l.split(','); return { t: +p[0], o: +p[1], h: +p[2], l: +p[3], c: +p[4], v: +p[5] }; }); }

// usuwa pojedyncze błędne knoty (świeca, której high/low odbiega >2,5% od sąsiednich cen i zamknięcia/otwarcia)
function clean(c) {
  let chg = 0; const out = c.map(b => ({ ...b }));
  for (let i = 1; i < c.length - 1; i++) {
    const b = c[i], refH = Math.max(c[i - 1].c, b.o, b.c, c[i + 1].o), refL = Math.min(c[i - 1].c, b.o, b.c, c[i + 1].o);
    if (b.h > refH * 1.025) { out[i].h = refH * 1.005; chg++; }
    if (b.l < refL * 0.975) { out[i].l = refL * 0.995; chg++; }
  }
  return { c: out, chg };
}

// brutto R dla każdej świecy sygnałowej, dla każdego (stop, kierunek, cel); koszty doliczane przy agregacji
function grossOutcomes(c) {
  const n = c.length, K = KS.length, G = {}, Hh = {};
  for (let si = 0; si < SS.length; si++) for (const d of [1, -1]) {
    const s = SS[si], key = si + ':' + d;
    G[key] = KS.map(() => new Float32Array(n).fill(NaN)); Hh[key] = KS.map(() => new Uint8Array(n));
    for (let i = 0; i < n - 1; i++) {
      const entry = c[i + 1].o, stop = entry * (1 - d * s), tg = KS.map(k => entry * (1 + d * k * s));
      const res = new Array(K).fill(NaN), done = new Array(K).fill(false); let left = K; const last = Math.min(n - 1, i + H);
      for (let j = i + 1; j <= last && left > 0; j++) {
        const b = c[j], hitStop = d > 0 ? b.l <= stop : b.h >= stop;
        if (hitStop) { const px = d > 0 ? Math.min(b.o, stop) : Math.max(b.o, stop), g = d * (px / entry - 1) / s; for (let q = 0; q < K; q++) if (!done[q]) { res[q] = g; done[q] = true; } left = 0; break; }
        for (let q = 0; q < K; q++) if (!done[q] && (d > 0 ? b.h >= tg[q] : b.l <= tg[q])) { res[q] = KS[q]; done[q] = true; Hh[key][q][i] = 1; left--; }
      }
      if (left > 0) { if (last === i + H) { const m = d * (c[last].c / entry - 1) / s; for (let q = 0; q < K; q++) if (!done[q]) res[q] = m; } }
      for (let q = 0; q < K; q++) G[key][q][i] = res[q];
    }
  }
  return { G, Hh };
}

function signals(c) {
  const n = c.length, cl = c.map(b => b.c), S = {};
  const names = ['EMA50', 'EMA100', 'EMA200', 'MOM30', 'MOM60', 'MOM120', 'BRK20', 'BRK55', 'EMA100_ODW', 'MOM60_ODW', 'LONG', 'SHORT'];
  for (const k of names) S[k] = new Int8Array(n);
  const E = { 50: P.ema(cl, 50), 100: P.ema(cl, 100), 200: P.ema(cl, 200) };
  for (let i = 250; i < n - 1; i++) {
    for (const e of [50, 100, 200]) S['EMA' + e][i] = cl[i] > E[e][i] ? 1 : -1;
    for (const m of [30, 60, 120]) S['MOM' + m][i] = cl[i] > cl[i - m] ? 1 : -1;
    for (const N of [20, 55]) { let hi = -Infinity, lo = Infinity; for (let j = i - N; j < i; j++) { if (c[j].h > hi) hi = c[j].h; if (c[j].l < lo) lo = c[j].l; } S['BRK' + N][i] = c[i].c > hi ? 1 : c[i].c < lo ? -1 : 0; }
    S.EMA100_ODW[i] = -S.EMA100[i]; S.MOM60_ODW[i] = -S.MOM60[i]; S.LONG[i] = 1; S.SHORT[i] = -1;
  }
  return S;
}

class Cl { // średnia z błędem odpornym na klastry miesięczne
  constructor() { this.n = 0; this.s = 0; this.h = 0; this.m = new Map(); }
  add(x, t, hit) { this.n++; this.s += x; this.h += hit || 0; const k = Math.floor(t / (30 * DAY)), a = this.m.get(k) || [0, 0]; a[0] += x; a[1]++; this.m.set(k, a); }
  mean() { return this.n ? this.s / this.n : NaN; }
  se() { const mu = this.mean(); let ss = 0; for (const [S, q] of this.m.values()) { const d = S - mu * q; ss += d * d; } return Math.sqrt(ss) / this.n; }
  t() { const s = this.se(); return s > 0 ? this.mean() / s : NaN; }
}

const f2 = (x, d = 2) => Number.isFinite(x) ? (x >= 0 ? '+' : '') + x.toFixed(d) : '–';
const pc = (x, d = 0) => Number.isFinite(x) ? (x * 100).toFixed(d) + '%' : '–';

// statystyka R netto dla sygnału (lub losowego kierunku), w oknie czasu [t0,t1)
function stat(ctx, sig, si, qi, t0, t1, sl, mode) { // mode: 'sig' | 'rand' | 'diff'
  const { c, G, Hh } = ctx, s = SS[si], cost = (FEE + 2 * sl) / s, A = new Cl(), Lk = G[si + ':1'][qi], Sk = G[si + ':-1'][qi], Lh = Hh[si + ':1'][qi], Sh = Hh[si + ':-1'][qi];
  for (let i = 250; i < c.length - 1; i++) {
    const t = c[i].t; if (t < t0 || t >= t1) continue;
    const rl = Lk[i] - cost, rs = Sk[i] - cost; if (!(rl === rl) || !(rs === rs)) continue;
    const rr = 0.5 * (rl + rs), hr = 0.5 * (Lh[i] + Sh[i]);
    if (mode === 'rand') { A.add(rr, t, hr); continue; }
    const d = sig ? sig[i] : 0; if (!d) continue;
    const r = d > 0 ? rl : rs, h = d > 0 ? Lh[i] : Sh[i];
    A.add(mode === 'diff' ? r - rr : r, t, h);
  }
  return A;
}

const T = (s) => Date.parse(s + 'T00:00:00Z');
const PER = { ALL: [T('2000-01-01'), T('2100-01-01')], NOWA: [T('2022-04-08'), T('2024-07-01')], STARA: [T('2024-07-01'), T('2100-01-01')], H2026: [T('2026-01-01'), T('2100-01-01')] };
const HALVES = []; for (let y = 2022; y <= 2026; y++) for (const h of [0, 1]) HALVES.push([y + 'H' + (h + 1), T(y + (h ? '-07-01' : '-01-01')), T(h ? (y + 1) + '-01-01' : y + '-07-01')]);

const out = []; const log = (...a) => { const s = a.join(' '); out.push(s); console.log(s); };

function describe(name, ctx) {
  const c = ctx.c; log(`\n### ${name}: ${c.length} świec 4H, ${new Date(c[0].t).toISOString().slice(0, 10)} .. ${new Date(c[c.length - 1].t).toISOString().slice(0, 10)}, oczyszczone knoty: ${ctx.chg}`);
}

function vr(c, t0, t1, q) { // wskaźnik wariancji VR(q) na zwrotach 4H (nakładające się), opis a nie test
  const r = []; for (let i = 1; i < c.length; i++) if (c[i].t >= t0 && c[i].t < t1) r.push(Math.log(c[i].c / c[i - 1].c));
  const n = r.length; if (n < 200) return NaN; const m = r.reduce((a, b) => a + b, 0) / n; let v1 = 0; for (const x of r) v1 += (x - m) ** 2; v1 /= n - 1;
  let vq = 0, cnt = 0; for (let i = q; i <= n; i++) { let s = 0; for (let j = i - q; j < i; j++) s += r[j] - m; vq += s * s; cnt++; } vq /= cnt; return vq / (q * v1);
}

function sectionRand(name, ctx) {
  describe(name, ctx);
  const c = ctx.c, si = 1, qi = KS.indexOf(10);
  log(`Półrocza (stop 1%, cel 10R, poślizg ${SLIP * 100}%/stronę): zmiana ceny, R losowego kierunku / tylko long / tylko short, trafność long/short (fair ≈ ${pc(1 / 11, 1)}), VR(6) VR(18)`);
  for (const [lab, a, b] of HALVES) {
    const bars = c.filter(x => x.t >= a && x.t < b); if (bars.length < 300) continue;
    const ch = bars[bars.length - 1].c / bars[0].o - 1;
    const R = stat(ctx, null, si, qi, a, b, SLIP, 'rand'), L = stat(ctx, ctx.S.LONG, si, qi, a, b, SLIP, 'sig'), Sx = stat(ctx, ctx.S.SHORT, si, qi, a, b, SLIP, 'sig');
    log(`  ${lab}: cena ${pc(ch)}  R_los ${f2(R.mean())} (t ${f2(R.t(), 1)})  long ${f2(L.mean())} short ${f2(Sx.mean())}  trafność L ${pc(L.h / L.n, 1)} S ${pc(Sx.h / Sx.n, 1)}  VR6 ${f2(vr(c, a, b, 6), 2).replace('+', '')} VR18 ${f2(vr(c, a, b, 18), 2).replace('+', '')}`);
  }
}

function sectionSignals(name, ctx, periods) {
  describe(name, ctx);
  const names = ['LONG', 'SHORT', 'EMA50', 'EMA100', 'EMA200', 'MOM30', 'MOM60', 'MOM120', 'BRK20', 'BRK55', 'EMA100_ODW', 'MOM60_ODW'], si = 1, qi = KS.indexOf(10);
  log(`Stop 1%, cel 10R, poślizg ${SLIP * 100}%/stronę: R netto sygnału | wartość dodana vs losowy kierunek (t) | trafność (próg opłacalności ≈ ${pc((1 + (FEE + 2 * SLIP) / SS[si]) / 11, 1)})`);
  for (const [pn, [a, b]] of Object.entries(periods)) {
    const R = stat(ctx, null, si, qi, a, b, SLIP, 'rand');
    log(`  [${pn}] losowy kierunek: n ${R.n} R ${f2(R.mean())} (t ${f2(R.t(), 1)}) trafność ${pc(R.h / R.n, 1)}`);
    for (const nm of names) {
      const A = stat(ctx, ctx.S[nm], si, qi, a, b, SLIP, 'sig'), D = stat(ctx, ctx.S[nm], si, qi, a, b, SLIP, 'diff');
      if (!A.n) continue;
      log(`    ${nm.padEnd(11)} n ${String(A.n).padStart(5)}  R ${f2(A.mean())} (t ${f2(A.t(), 1)})  dodane ${f2(D.mean())} (t ${f2(D.t(), 1)})  trafność ${pc(A.h / A.n, 1)}`);
    }
  }
}

function sectionMatrix(name, ctx, sig, periods) {
  log(`\n### ${name}: siatka stop × cel, sygnał ${sig}, R netto (t) | losowy kierunek`);
  for (const [pn, [a, b]] of Object.entries(periods)) {
    log(`  [${pn}]  cel→  ${KS.map(k => (k + 'R').padStart(18)).join('')}`);
    for (let si = 0; si < SS.length; si++) {
      const row = KS.map((k, qi) => { const A = stat(ctx, ctx.S[sig], si, qi, a, b, SLIP, 'sig'), R = stat(ctx, null, si, qi, a, b, SLIP, 'rand'); return (f2(A.mean()) + '(' + f2(A.t(), 1) + ')|' + f2(R.mean())).padStart(18); });
      log(`   stop ${pc(SS[si], 1).padEnd(5)}     ${row.join('')}`);
    }
  }
}

function sectionSlip(name, ctx, sig, periods) {
  log(`\n### ${name}: wrażliwość na poślizg, sygnał ${sig}, stop 1%, cel 10R (R netto)`);
  const si = 1, qi = KS.indexOf(10);
  for (const [pn, [a, b]] of Object.entries(periods)) log(`  [${pn}] ` + [0, 0.0003, 0.0006, 0.001].map(sl => { const A = stat(ctx, ctx.S[sig], si, qi, a, b, sl, 'sig'); return `poślizg ${(sl * 100).toFixed(2)}%: ${f2(A.mean())} (t ${f2(A.t(), 1)})`; }).join('  |  '));
}

// ---------- symulacja konta: jedna pozycja naraz, wejście gdy płasko i jest sygnał, stały ułamek kapitału ----------
function seqTrades(ctx, dirFn, si, qi, t0, t1, sl) { // zwraca listę {i, r} kolejnych niezależnych transakcji
  const { c, G } = ctx, s = SS[si], cost = (FEE + 2 * sl) / s, tr = []; let i = 250;
  while (i < c.length - 1) {
    if (c[i].t < t0) { i++; continue; } if (c[i].t >= t1) break;
    const d = dirFn(i); if (!d) { i++; continue; }
    const g = G[si + ':' + d][qi][i]; if (!(g === g)) break;
    // czas trwania: ponownie szukamy wyjścia (stop/cel) by wiedzieć, kiedy pozycja wolna
    const entry = c[i + 1].o, stop = entry * (1 - d * s), tgt = entry * (1 + d * KS[qi] * s); let j = i + 1;
    for (; j < Math.min(c.length, i + 1 + H); j++) { const b = c[j]; if (d > 0 ? b.l <= stop : b.h >= stop) break; if (d > 0 ? b.h >= tgt : b.l <= tgt) break; }
    tr.push({ i, t: c[i].t, r: g - cost }); i = j + 1;
  }
  return tr;
}

function equityRun(trades, risk, start) { let eq = start, peak = eq, minEq = eq, touched = false; for (const x of trades) { eq += eq * risk * x.r; if (eq <= 0.5) { eq = 0; break; } if (eq > peak) peak = eq; if (eq < minEq) minEq = eq; if (eq >= 10000) touched = true; } return { eq, touched, peak, minEq }; }

function mulberry(seed) { return function () { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

function sectionAccount(name, ctx) {
  log(`\n### ${name}: konto 200 USD, jedna pozycja naraz, stały ułamek kapitału ryzykowany na transakcję, okna 1-roczne co 14 dni, poślizg ${SLIP * 100}%/stronę`);
  const windows = []; const t0 = ctx.c[250].t, tEnd = ctx.c[ctx.c.length - 1].t;
  for (let t = t0; t + 365 * DAY <= tEnd; t += 14 * DAY) windows.push(t);
  const rules = { EMA100: i => ctx.S.EMA100[i], MOM60: i => ctx.S.MOM60[i], EMA200: i => ctx.S.EMA200[i], BRK55: i => ctx.S.BRK55[i], LONG: () => 1 };
  const rng = mulberry(7); const rnd = () => (rng() < 0.5 ? 1 : -1);
  rules.LOSOWY = rnd;
  for (const [si, qi] of [[1, KS.indexOf(10)], [1, KS.indexOf(5)], [2, KS.indexOf(5)]]) {
    log(`  stop ${pc(SS[si], 1)} cel ${KS[qi]}R (okna 1-roczne: ${windows.length}); na transakcję R średnio i liczba transakcji/rok`);
    for (const [rn, fn] of Object.entries(rules)) {
      const per = windows.map(t => seqTrades(ctx, fn, si, qi, t, t + 365 * DAY, SLIP));
      const meanR = per.reduce((a, b) => a + b.reduce((x, y) => x + y.r, 0), 0) / Math.max(1, per.reduce((a, b) => a + b.length, 0)), nTr = per.reduce((a, b) => a + b.length, 0) / per.length;
      const cells = [0.025, 0.05, 0.1].map(rk => {
        const E = per.map(tr => equityRun(tr, rk, 200)), ends = E.map(e => e.eq).sort((a, b) => a - b), q = p => ends[Math.min(ends.length - 1, Math.floor(p * ends.length))];
        return `ryz ${pc(rk, 1)}: mediana ${q(0.5).toFixed(0)} [10%:${q(0.1).toFixed(0)} 90%:${q(0.9).toFixed(0)}] dotyk10k ${pc(E.filter(e => e.touched).length / E.length)} poniżej200 ${pc(E.filter(e => e.eq < 200).length / E.length)} spalone ${pc(E.filter(e => e.eq < 20).length / E.length)}`;
      });
      log(`    ${rn.padEnd(7)} R/trans ${f2(meanR)} trans/rok ${nTr.toFixed(0)}  | ${cells.join('  | ')}`);
    }
  }
}

function main(outFile) {
  const sets = {
    'PAXG spot': 'data/SPOT_PAXGUSDT_4h.csv', 'XAUT spot': 'data/SPOT_XAUTUSDT_4h.csv',
    'PAXG perp': 'data/PAXGUSDT_4H.csv', 'XAUT perp': 'data/XAUTUSDT_4H.csv', 'XAU perp': 'data/XAUUSDT_4H.csv', 'XAG perp': 'data/XAGUSDT_4H.csv',
    'BTC perp': 'data/BTCUSDT_4H.csv', 'ETH perp': 'data/ETHUSDT_4H.csv', 'SOL perp': 'data/SOLUSDT_4H.csv'
  };
  const ctxs = {};
  for (const [nm, f] of Object.entries(sets)) {
    if (!fs.existsSync(path.resolve(__dirname, f))) continue; const raw = load(f), cl = clean(raw);
    // kontrola crypto tylko w oknie złota spot (od 2022-04), by porównać ten sam okres
    const c = (nm.startsWith('BTC') || nm.startsWith('ETH') || nm.startsWith('SOL')) ? cl.c.filter(b => b.t >= T('2021-10-01')) : cl.c;
    const o = grossOutcomes(c); ctxs[nm] = { c, chg: cl.chg, S: signals(c), ...o };
  }
  const gold = ctxs['PAXG spot'];
  log('# Złoto: test trendu po kosztach (4H) — ' + new Date().toISOString().slice(0, 10));
  sectionRand('PAXG spot (od 2022-04)', gold);
  sectionSignals('PAXG spot', gold, { 'NOWA próba 2022-04..2024-06': PER.NOWA, 'STARA próba 2024-07..2026-12': PER.STARA, 'WSZYSTKO': PER.ALL, '2026 (szczyt i spadek)': PER.H2026 });
  for (const sig of ['EMA100', 'MOM60', 'EMA200']) sectionMatrix('PAXG spot', gold, sig, { 'NOWA próba': PER.NOWA, 'STARA próba': PER.STARA });
  for (const sig of ['EMA100', 'MOM60']) sectionSlip('PAXG spot', gold, sig, { 'NOWA': PER.NOWA, 'STARA': PER.STARA, 'WSZYSTKO': PER.ALL });
  // te same złoto na innych instrumentach (to samo zdarzenia rynkowe, inna cena/płynność)
  for (const nm of ['PAXG perp', 'XAUT perp', 'XAU perp', 'XAG perp']) { sectionRand(nm, ctxs[nm]); sectionSignals(nm, ctxs[nm], { 'WSZYSTKO': PER.ALL, '2026': PER.H2026 }); }
  // kontrola: czy te same reguły działają na kryptowalutach w tym samym okresie
  for (const nm of ['BTC perp', 'ETH perp', 'SOL perp']) { if (!ctxs[nm]) continue; sectionSignals(nm + ' (kontrola)', ctxs[nm], { 'NOWA 2022-04..2024-06': PER.NOWA, 'STARA 2024-07..': PER.STARA }); }
  sectionAccount('PAXG spot', gold);
  const txt = out.join('\n') + '\n'; fs.writeFileSync(outFile || 'results_gold.txt', txt);
}

if (require.main === module) main(process.argv[2]);
module.exports = { clean, grossOutcomes, signals, load };
