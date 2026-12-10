/* Sekwencje świec w OBIE strony: po 1, 2 lub 3 świecach (zielona/czerwona) wejście w long albo short na otwarciu następnej świecy,
 * wyjście po h = 1, 2, 4 świecach. Kombinacje z: wielkością ostatniej świecy (duża ≥ 1 ATR, mała < 0,4 ATR), wolumenem (≥ 1,5× MA20),
 * trendem (cena nad/pod EMA50 tego samego interwału). 14 sekwencji × 3 wielkości × 2 wolumeny × 3 trendy = 252 warunków × 3 horyzonty × 8 interwałów.
 * Zwrot korygowany o dryf pary, t liczone na średnich z kubełków czasu (korelacja zdarzeń i par), opłata 0,12% (taker w obie strony).
 * Odkrycie: BTC/ETH/SOL; potwierdzenie: inne pary (tam gdzie są dane). node sekwencje.js [wyniki.txt] */
'use strict';
const fs = require('fs');
const B = require('./backtest.js');
const P = require(fs.existsSync(__dirname + '/patterns.js') ? './patterns.js' : '../patterns.js');
const FEE = 0.0012, HZ = [1, 2, 4], T0 = Date.UTC(2019, 0, 1), TEND = Date.UTC(2027, 0, 1);
const TFS = ['1m', '5m', '15m', '30m', '1H', '4H', '12H', '1D'];
const TFMS = { '1m': 6e4, '5m': 3e5, '15m': 9e5, '30m': 18e5, '1H': 36e5, '4H': 144e5, '12H': 432e5, '1D': 864e5 };
const DISC = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT'];
const CONF = { '1m': [], '5m': [], '15m': ['XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT'], '30m': ['XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT'], '1H': ['XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT'],
  '4H': ['XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT', 'BNBUSDT', 'AVAXUSDT'], '12H': ['XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT', 'BNBUSDT', 'AVAXUSDT'], '1D': ['XRPUSDT', 'ADAUSDT', 'LINKUSDT', 'DOGEUSDT', 'BNBUSDT', 'AVAXUSDT'] };
const SEQS = []; for (let k = 1; k <= 3; k++) for (let m = 0; m < (1 << k); m++) { let s = ''; for (let j = k - 1; j >= 0; j--) s += (m >> j) & 1 ? 'Z' : 'C'; SEQS.push(s); } // Z = zielona, C = czerwona
const SIZES = ['każda', 'duża', 'mała'], VOLS = ['każdy', 'wysoki'], TRENDS = ['każdy', 'nad EMA50', 'pod EMA50'];
const NC = SEQS.length * SIZES.length * VOLS.length * TRENDS.length;
const cid = (a, b, c, d) => ((a * SIZES.length + b) * VOLS.length + c) * TRENDS.length + d;
const cname = id => { const d = id % 3, c = Math.floor(id / 3) % 2, b = Math.floor(id / 6) % 3, a = Math.floor(id / 18); return `${SEQS[a]} | świeca ${SIZES[b]} | wolumen ${VOLS[c]} | cena ${TRENDS[d]}`; };

function evalSet(pairs, tf) {
  const out = HZ.map(() => ({ n: new Float64Array(NC), sr: new Float64Array(NC), sadj: new Float64Array(NC), buckets: null }));
  const bucketMs = HZ.map(h => Math.max(864e5, h * TFMS[tf])), nb = bucketMs.map(b => Math.ceil((TEND - T0) / b) + 1);
  const bs = HZ.map((h, k) => new Float64Array(NC * nb[k])), bn = HZ.map((h, k) => new Uint32Array(NC * nb[k]));
  for (const p of pairs) {
    const c = p.c, n = c.length, A = P.atr(c, 14), ema = new Float64Array(n); ema[0] = c[0].c; for (let i = 1; i < n; i++) ema[i] = ema[i - 1] + (c[i].c - ema[i - 1]) * 2 / 51;
    const mu = HZ.map(h => { let s = 0, q = 0; for (let i = 0; i + 1 + h < n; i += h) { s += c[i + 1 + h].o / c[i + 1].o - 1; q++; } return q ? s / q : 0; });
    const col = new Uint8Array(n); for (let i = 0; i < n; i++) col[i] = c[i].c > c[i].o ? 1 : 0;
    const vs = new Float64Array(n + 1); for (let i = 0; i < n; i++) vs[i + 1] = vs[i] + c[i].v;
    for (let i = 60; i < n - 1; i++) {
      if (!(A[i] > 0)) continue;
      const body = Math.abs(c[i].c - c[i].o) / A[i], sz = body >= 1 ? [0, 1] : body < 0.4 ? [0, 2] : [0];
      const vma = (vs[i] - vs[i - 20]) / 20, vl = c[i].v >= 1.5 * vma ? [0, 1] : [0];
      const tr = c[i].c > ema[i] ? [0, 1] : [0, 2];
      // sekwencje kończące się na i
      const seqIdx = [];
      let idx = 0, base = 0;
      for (let k = 1; k <= 3; k++) { let m = 0; for (let j = k - 1; j >= 0; j--) m = (m << 1) | col[i - j]; seqIdx.push(base + m); base += (1 << k); }
      for (let hk = 0; hk < HZ.length; hk++) {
        const h = HZ[hk]; if (i + 1 + h >= n) continue;
        const r = c[i + 1 + h].o / c[i + 1].o - 1, adj = r - mu[hk], b = Math.floor((c[i + 1].t - T0) / bucketMs[hk]);
        if (b < 0 || b >= nb[hk]) continue;
        for (const a of seqIdx) for (const s of sz) for (const v of vl) for (const t of tr) {
          const id = cid(a, s, v, t); out[hk].n[id]++; out[hk].sr[id] += r; out[hk].sadj[id] += adj; bs[hk][id * nb[hk] + b] += adj; bn[hk][id * nb[hk] + b]++;
        }
      }
    }
  }
  const res = HZ.map(() => new Array(NC));
  for (let hk = 0; hk < HZ.length; hk++) for (let id = 0; id < NC; id++) {
    const n = out[hk].n[id]; if (n < 30) { res[hk][id] = null; continue; }
    const m = out[hk].sadj[id] / n; let ssq = 0;
    for (let b = 0; b < nb[hk]; b++) { const cnt = bn[hk][id * nb[hk] + b]; if (cnt) { const d = bs[hk][id * nb[hk] + b] - cnt * m; ssq += d * d; } }
    const se = Math.sqrt(ssq) / n; // błąd standardowy odporny na klastry (kubełki czasu)
    res[hk][id] = { n, adj: m, raw: out[hk].sr[id] / n, t: se > 0 ? m / se : 0 };
  }
  return res;
}

function main(outFile) {
  const lines = []; const log = x => { lines.push(x); console.log(x); };
  const f = (x, w = 6) => (x * 100).toFixed(3).padStart(w + 2);
  const all = [], plain = {};
  for (const tf of TFS) {
    const load = list => list.filter(s => fs.existsSync(`data/${s}_${tf}.csv`)).map(s => ({ s, c: B.loadCsv(`data/${s}_${tf}.csv`) }));
    const D = evalSet(load(DISC), tf), C = CONF[tf].length ? evalSet(load(CONF[tf]), tf) : null;
    for (let hk = 0; hk < HZ.length; hk++) for (let id = 0; id < NC; id++) { const d = D[hk][id]; if (!d) continue; const c = C ? C[hk][id] : null; all.push({ tf, h: HZ[hk], id, d, c }); }
    plain[tf] = { D, C };
  }
  log(`SEKWENCJE ŚWIEC W OBIE STRONY: ${all.length} testów (warunki × 3 horyzonty × 8 interwałów); opłata 0,12%; Z = zielona, C = czerwona (ostatnia świeca po prawej)`);
  log(`Próg Bonferroniego dla ${all.length} testów: |t| ≥ ${(Math.sqrt(2) * erfinv(1 - 0.05 / all.length)).toFixed(1)}; przypadkiem |t| ≥ 3 oczekiwane ~${(all.length * 0.0027).toFixed(0)}, |t| ≥ 4 ~${(all.length * 0.00006).toFixed(1)}`);
  log('t > 0: po warunku cena rośnie (long), t < 0: spada (short). korekta = średni zwrot po warunku minus dryf pary; netto = zwrot kierunku efektu po opłacie (z dryfem).');
  // 1. czyste sekwencje, bez filtrów (wszystkie "każda | każdy | każdy")
  log('\n=== CZYSTE SEKWENCJE (bez filtrów): korekta % [t], dla h = 1 / 2 / 4 świece; odkrycie BTC/ETH/SOL | potwierdzenie inne pary ===');
  for (const tf of TFS) {
    log(`\n-- ${tf} --`);
    for (const sq of ['Z', 'ZZ', 'ZZZ', 'C', 'CC', 'CCC']) {
      const a = SEQS.indexOf(sq), id = cid(a, 0, 0, 0), D = plain[tf].D, C = plain[tf].C;
      const cell = (R, hk) => R && R[hk][id] ? `${f(R[hk][id].adj, 5)}% [${R[hk][id].t.toFixed(1).padStart(5)}]` : '   brak   ';
      log(`${sq.padEnd(4)} | odkrycie: ${[0, 1, 2].map(hk => cell(D, hk)).join('  ')} | potw.: ${C ? [0, 1, 2].map(hk => cell(C, hk)).join('  ') : '—'}`);
    }
  }
  // 2. najlepsze po |t| z netto > 0 w kierunku efektu
  const net = a => (a.d.adj >= 0 ? a.d.raw : -a.d.raw) - FEE;
  const ranked = all.slice().sort((a, b) => Math.abs(b.d.t) - Math.abs(a.d.t));
  const nz3 = all.filter(a => Math.abs(a.d.t) >= 3).length, nz4 = all.filter(a => Math.abs(a.d.t) >= 4).length;
  const prof = all.filter(a => net(a) > 0), profT = prof.filter(a => Math.abs(a.d.t) >= 3);
  log(`\n=== PODSUMOWANIE: |t| ≥ 3: ${nz3}, |t| ≥ 4: ${nz4}; z dodatnim netto po opłacie: ${prof.length} (z czego |t| ≥ 3: ${profT.length}) ===`);
  log('\n=== 15 NAJSILNIEJSZYCH (po |t|) ===');
  const line = a => { const dir = a.d.adj >= 0 ? 'LONG ' : 'SHORT'; const c = a.c; return `${a.tf.padEnd(3)} h=${a.h} ${dir} ${cname(a.id).padEnd(52)} n=${String(a.d.n).padStart(6)} korekta ${f(a.d.adj, 5)}% t=${a.d.t.toFixed(1).padStart(5)} netto ${f(net(a), 5)}% | potw: ${c ? `n=${c.n} korekta ${f(c.adj, 5)}% t=${c.t.toFixed(1)}` : '—'}`; };
  for (const a of ranked.slice(0, 15)) log(line(a));
  log('\n=== 15 NAJLEPSZYCH Z DODATNIM NETTO PO OPŁACIE, które mają potwierdzenie tego samego znaku (t ≥ 2 na innych parach) ===');
  const good = prof.filter(a => a.c && Math.sign(a.c.t) === Math.sign(a.d.t) && Math.abs(a.c.t) >= 2).sort((a, b) => Math.abs(b.d.t) - Math.abs(a.d.t));
  log(`takich jest ${good.length}`);
  for (const a of good.slice(0, 15)) log(line(a));
  if (outFile) fs.writeFileSync(outFile, lines.join('\n') + '\n');
  return { all, good };
}
function erfinv(x) { const a = 0.147, ln = Math.log(1 - x * x), t = 2 / (Math.PI * a) + ln / 2; return Math.sign(x) * Math.sqrt(Math.sqrt(t * t - ln / a) - t); }
module.exports = { main, evalSet, cname, SEQS };
if (require.main === module) main(process.argv[2]);
