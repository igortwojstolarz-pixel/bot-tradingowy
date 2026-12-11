/* Cofnięcie w trendzie: cena nad EMA(n) i k czerwonych świec z rzędu -> LONG; cena pod EMA(n) i k zielonych z rzędu -> SHORT;
 * trzymanie h świec, wejście na otwarciu następnej świecy. Kontrola: sam kierunek trendu bez cofnięcia (k = 0) w tym samym reżimie,
 * żeby odjąć dryf (long w hossie zawsze wygląda dobrze). t odporne na klastry (bloki czasu o długości max(doba, h świec), bo trzymania nakładają się). Opłata 0,12%. 9 par; podział na BTC/ETH/SOL i resztę oraz po latach.
 * node pullback.js [wyniki.txt] */
'use strict';
const fs = require('fs'), B = require('./backtest.js');
const PAIRS = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT', 'BNBUSDT', 'AVAXUSDT'], FIRST3 = PAIRS.slice(0, 3);
const FEE = 0.0012, HZ = [1, 2, 4, 8], KS = [1, 2, 3], EMAS = [50, 100, 200];
const TFMS = { '1H': 36e5, '4H': 144e5, '12H': 432e5, '1D': 864e5 };
const lines = []; const log = x => { lines.push(x); console.log(x); };
const ema = (c, n) => { const o = new Float64Array(c.length), a = 2 / (n + 1); o[0] = c[0].c; for (let i = 1; i < c.length; i++) o[i] = o[i - 1] + (c[i].c - o[i - 1]) * a; return o; };
function stats(ev) { // ev: [{x (netto surowe kierunkowe), adj, t, y}] ; zwraca średnie i t klastrowe
  const n = ev.length; if (n < 20) return null;
  const m = ev.reduce((a, e) => a + e.adj, 0) / n, cl = new Map();
  for (const e of ev) cl.set(e.day, (cl.get(e.day) || 0) + e.adj - m);
  let ssq = 0; for (const v of cl.values()) ssq += v * v;
  return { n, adj: m, net: ev.reduce((a, e) => a + e.x, 0) / n - FEE, t: ssq > 0 ? m / (Math.sqrt(ssq) / n) : 0 };
}
function run(tf, emaN, k, h, side) {
  const evAll = [], byYear = {}, ev3 = [], evR = [];
  for (const s of PAIRS) {
    const f = `data/${s}_${tf}.csv`; if (!fs.existsSync(f)) continue;
    const c = B.loadCsv(f), E = ema(c, emaN), n = c.length;
    // baza: średnia kierunkowego zwrotu we wszystkich świecach danego reżimu
    const base = { up: [0, 0], dn: [0, 0] };
    for (let i = emaN; i + 1 + h < n; i++) { const r = c[i + 1 + h].o / c[i + 1].o - 1; if (c[i].c > E[i]) { base.up[0] += r; base.up[1]++; } else { base.dn[0] -= r; base.dn[1]++; } }
    const bUp = base.up[0] / Math.max(1, base.up[1]), bDn = base.dn[0] / Math.max(1, base.dn[1]);
    for (let i = emaN; i + 1 + h < n; i++) {
      const up = c[i].c > E[i]; if ((side === 'L') !== up) continue;
      let ok = true; for (let j = 0; j < k; j++) { const red = c[i - j].c <= c[i - j].o; if (side === 'L' ? !red : red) { ok = false; break; } }
      if (!ok) continue;
      const r = c[i + 1 + h].o / c[i + 1].o - 1, x = side === 'L' ? r : -r, e = { x, adj: x - (side === 'L' ? bUp : bDn), day: Math.floor(c[i + 1].t / Math.max(864e5, h * TFMS[tf])), y: new Date(c[i + 1].t).getUTCFullYear() };
      evAll.push(e); (FIRST3.includes(s) ? ev3 : evR).push(e); (byYear[e.y] = byYear[e.y] || []).push(e);
    }
  }
  return { all: stats(evAll), f3: stats(ev3), rest: stats(evR), byYear: Object.fromEntries(Object.entries(byYear).map(([y, v]) => [y, stats(v)])) };
}
const f2 = x => (x * 100).toFixed(2).padStart(6);
const rows = [];
for (const tf of ['1H', '4H', '12H', '1D']) for (const emaN of EMAS) for (const side of ['L', 'S']) for (const k of KS) for (const h of HZ) {
  const r = run(tf, emaN, k, h, side); if (r.all) rows.push({ tf, emaN, side, k, h, r });
}
log(`COFNIĘCIE W TRENDZIE – ${rows.length} testów (4 interwały × 3 EMA × 2 strony × 3 serie × 4 horyzonty), 9 par, opłata 0,12%`);
log('LONG = cena nad EMA i k czerwonych świec z rzędu; SHORT = cena pod EMA i k zielonych z rzędu. "wartość dodana" = zwrot minus średni zwrot tej samej strony w tym reżimie bez cofnięcia (odjęty dryf).');
const sig = rows.filter(a => Math.abs(a.r.all.t) >= 3), pos = rows.filter(a => a.r.all.net > 0 && a.r.all.adj > 0);
log(`|t| ≥ 3: ${sig.length} (przypadkiem ~${(rows.length * 0.0027).toFixed(1)}), dodatnie netto i dodatnia wartość dodana: ${pos.length}/${rows.length}`);
const show = a => { const r = a.r, y = Object.keys(r.byYear).sort().filter(k => r.byYear[k]).map(k => `${k.slice(2)}:${f2(r.byYear[k].net).trim()}%`).join(' ');
  return `${a.tf.padEnd(3)} EMA${String(a.emaN).padEnd(3)} ${a.side === 'L' ? 'LONG ' : 'SHORT'} k=${a.k} h=${a.h} | n=${String(r.all.n).padStart(5)} netto ${f2(r.all.net)}% wartość dodana ${f2(r.all.adj)}% t=${r.all.t.toFixed(1).padStart(4)} | BTC/ETH/SOL ${r.f3 ? f2(r.f3.adj) + '% t=' + r.f3.t.toFixed(1) : '—'} | reszta ${r.rest ? f2(r.rest.adj) + '% t=' + r.rest.t.toFixed(1) : '—'} | netto wg lat ${y}`; };
log('\n--- 20 najsilniejszych (po |t| wartości dodanej) ---');
for (const a of rows.slice().sort((x, y) => Math.abs(y.r.all.t) - Math.abs(x.r.all.t)).slice(0, 20)) log(show(a));
log('\n--- 12 najlepszych z dodatnim netto i dodatnią wartością dodaną w OBU grupach par (BTC/ETH/SOL i reszta), po t ---');
const both = rows.filter(a => a.r.f3 && a.r.rest && a.r.all.net > 0 && a.r.f3.adj > 0 && a.r.rest.adj > 0).sort((x, y) => y.r.all.t - x.r.all.t);
log(`takich jest ${both.length} z ${rows.length}`);
for (const a of both.slice(0, 12)) log(show(a));
log('\n--- Średnia wartość dodana po interwałach i stronach (wszystkie k, h, EMA) ---');
for (const tf of ['1H', '4H', '12H', '1D']) for (const side of ['L', 'S']) { const s = rows.filter(a => a.tf === tf && a.side === side); log(`${tf.padEnd(3)} ${side === 'L' ? 'LONG ' : 'SHORT'} średnia wartość dodana ${f2(s.reduce((x, a) => x + a.r.all.adj, 0) / s.length)}%, średnie netto ${f2(s.reduce((x, a) => x + a.r.all.net, 0) / s.length)}%, dodatnie netto w ${s.filter(a => a.r.all.net > 0).length}/${s.length}`); }
if (process.argv[2]) fs.writeFileSync(process.argv[2], lines.join('\n') + '\n');
