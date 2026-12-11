/* Wykrywanie patternów – wspólny moduł dla strony (przeglądarka) i backtestu (Node).
 * Świece: {t (ms), o, h, l, c, v}. Sygnał na zamknięciu świecy i; używa tylko danych <= i
 * (pivoty potwierdzone po k świecach, więc bez zaglądania w przyszłość). */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.Patterns = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const DEF = {
    k: 3,               // pivot = ekstremum względem k świec z każdej strony
    lookback: 80,       // jak daleko wstecz szukamy poziomów
    minRangeAtr: 0.6,   // minimalna wielkość świecy sygnałowej (w ATR)
    zoneAtr: 0.5,       // "przy strefie" = w odległości 0,5 ATR od poziomu swing
    touchAtr: 0.3,      // dotknięcie poziomu bez przebicia (odrzucenie)
    dtTolAtr: 0.5,      // tolerancja równości dwóch den / szczytów
    dtMinGap: 6, dtMaxGap: 80, dtRecent: 40, dtMinHeightAtr: 1.5,
    chochRecent: 60
  };

  function atr(c, n) {
    n = n || 14;
    const out = new Array(c.length).fill(NaN);
    let prev = 0, sum = 0;
    for (let i = 0; i < c.length; i++) {
      const tr = i === 0 ? c[i].h - c[i].l
        : Math.max(c[i].h - c[i].l, Math.abs(c[i].h - c[i - 1].c), Math.abs(c[i].l - c[i - 1].c));
      if (i < n) { sum += tr; if (i === n - 1) { prev = sum / n; out[i] = prev; } }
      else { prev = (prev * (n - 1) + tr) / n; out[i] = prev; }
    }
    return out;
  }

  function ema(v, n) {
    const out = new Array(v.length).fill(NaN), k = 2 / (n + 1);
    let e = null, s = 0;
    for (let i = 0; i < v.length; i++) {
      if (e === null) { s += v[i]; if (i === n - 1) { e = s / n; out[i] = e; } }
      else { e = v[i] * k + e * (1 - k); out[i] = e; }
    }
    return out;
  }

  function sma(v, n) {
    const out = new Array(v.length).fill(NaN);
    let s = 0;
    for (let i = 0; i < v.length; i++) {
      s += v[i];
      if (i >= n) s -= v[i - n];
      if (i >= n - 1) out[i] = s / n;
    }
    return out;
  }

  function findPivots(c, k) {
    const n = c.length, ph = new Array(n).fill(false), pl = new Array(n).fill(false);
    for (let p = k; p < n - k; p++) {
      let hi = true, lo = true;
      for (let j = 1; j <= k; j++) {
        if (!(c[p].h > c[p - j].h) || !(c[p].h >= c[p + j].h)) hi = false;
        if (!(c[p].l < c[p - j].l) || !(c[p].l <= c[p + j].l)) lo = false;
        if (!hi && !lo) break;
      }
      ph[p] = hi; pl[p] = lo;
    }
    return { ph, pl };
  }

  // poziomy, których żadna świeca między pivotem a i-1 jeszcze nie przebiła (najbliższe pierwsze)
  function unswept(c, list, i, side, lookback) {
    const res = [];
    for (let q = list.length - 1; q >= 0 && res.length < 6; q--) {
      const L = list[q];
      if (i - L.p > lookback) break;
      let ok = true;
      for (let j = L.p + 1; j <= i - 1; j++) {
        if (side === 'l' ? c[j].l < L.price : c[j].h > L.price) { ok = false; break; }
      }
      if (ok) res.push(L);
    }
    return res;
  }

  // czy cena leży przy którymś z ostatnich poziomów swing: różnica od poziomu w przedziale [-loTol, +hiTol]
  function nearZone(list, i, price, loTol, hiTol, lookback) {
    for (let q = list.length - 1; q >= 0; q--) {
      if (i - list[q].p > lookback) break;
      const d = price - list[q].price;
      if (d >= -loTol && d <= hiTol) return true;
    }
    return false;
  }

  function detect(c, userOpts) {
    const o = Object.assign({}, DEF, userOpts || {});
    const n = c.length, A = atr(c, 14), V = sma(c.map(x => x.v || 0), 20);
    const { ph, pl } = findPivots(c, o.k);
    const PH = [], PL = [], out = [];
    const push = (i, type, dir, extra) => out.push(Object.assign({
      i, t: c[i].t, type, dir, lo: c[i].l, hi: c[i].h, volx: V[i] > 0 ? c[i].v / V[i] : NaN
    }, extra));

    for (let i = 0; i < n; i++) {
      const p = i - o.k;
      if (p >= o.k) {
        if (ph[p]) PH.push({ p, price: c[p].h });
        if (pl[p]) PL.push({ p, price: c[p].l });
      }
      if (i < 30 || !(A[i] > 0)) continue;
      const b = c[i], a = A[i], range = b.h - b.l, body = Math.abs(b.c - b.o);
      if (range <= 0) continue;
      const lowL = unswept(c, PL, i, 'l', o.lookback), highL = unswept(c, PH, i, 'h', o.lookback);

      // 1) SWEEP: knot poza niezdobyty poziom + zamknięcie z powrotem
      let sl = null, ss = null;
      for (const L of lowL) if (b.l < L.price && b.c > L.price) { sl = L; break; }
      for (const H of highL) if (b.h > H.price && b.c < H.price) { ss = H; break; }
      if (sl && !ss) push(i, 'sweep', 'long', { level: sl.price, atZone: true });
      if (ss && !sl) push(i, 'sweep', 'short', { level: ss.price, atZone: true });

      // 2) ODRZUCENIE swing low / high (dotknięcie bez przebicia + świeca odrzucenia)
      if (range >= o.minRangeAtr * a) {
        for (const L of lowL) {
          if (b.l >= L.price && b.l <= L.price + o.touchAtr * a && b.c > b.o &&
              (Math.min(b.o, b.c) - b.l) >= 0.5 * range) { push(i, 'rejection', 'long', { level: L.price, atZone: true }); break; }
        }
        for (const H of highL) {
          if (b.h <= H.price && b.h >= H.price - o.touchAtr * a && b.c < b.o &&
              (b.h - Math.max(b.o, b.c)) >= 0.5 * range) { push(i, 'rejection', 'short', { level: H.price, atZone: true }); break; }
        }
      }

      // 3) BOS / CHoCH
      if (PH.length >= 2 && PL.length >= 2) {
        const hL = PH[PH.length - 1], hP = PH[PH.length - 2], lL = PL[PL.length - 1], lP = PL[PL.length - 2];
        const up = hL.price > hP.price && lL.price > lP.price;
        const down = hL.price < hP.price && lL.price < lP.price;
        if (i - hL.p <= o.chochRecent && b.c > hL.price && c[i - 1].c <= hL.price) {
          if (up) push(i, 'bos', 'long', { level: hL.price, atZone: true });
          else if (down) push(i, 'choch', 'long', { level: hL.price, atZone: true });
        }
        if (i - lL.p <= o.chochRecent && b.c < lL.price && c[i - 1].c >= lL.price) {
          if (down) push(i, 'bos', 'short', { level: lL.price, atZone: true });
          else if (up) push(i, 'choch', 'short', { level: lL.price, atZone: true });
        }
      }

      // "przy strefie": knot dotyka poziomu swing (do 0,5 ATR nad nim) albo go płytko przebija (do 1,5 ATR)
      const zoneL = nearZone(PL, i, b.l, 1.5 * a, o.zoneAtr * a, 100), zoneS = nearZone(PH, i, b.h, o.zoneAtr * a, 1.5 * a, 100);
      const big = range >= o.minRangeAtr * a, pv = c[i - 1];

      // 4) OBJĘCIE
      if (big && pv.c < pv.o && b.c > b.o && b.o <= pv.c && b.c >= pv.o && body > Math.abs(pv.c - pv.o))
        push(i, 'engulf', 'long', { atZone: zoneL });
      if (big && pv.c > pv.o && b.c < b.o && b.o >= pv.c && b.c <= pv.o && body > Math.abs(pv.c - pv.o))
        push(i, 'engulf', 'short', { atZone: zoneS });

      // 5) MŁOT / PIN BAR (długi knot, mały korpus)
      if (big) {
        const lw = Math.min(b.o, b.c) - b.l, uw = b.h - Math.max(b.o, b.c);
        if (lw >= 0.6 * range && lw >= 2 * body) push(i, 'hammer', 'long', { atZone: zoneL });
        if (uw >= 0.6 * range && uw >= 2 * body) push(i, 'hammer', 'short', { atZone: zoneS });
      }

      // 6) INSIDE BAR + FAKEY (fałszywe wybicie ze świecy matki, powrót do środka)
      if (i >= 2) {
        const m = c[i - 2], ib = c[i - 1];
        if (ib.h < m.h && ib.l > m.l) {
          const up = b.h > m.h && b.c < m.h && b.c > m.l, dn = b.l < m.l && b.c > m.l && b.c < m.h;
          if (up && !dn) push(i, 'fakey', 'short', { atZone: zoneS });
          if (dn && !up) push(i, 'fakey', 'long', { atZone: zoneL });
        }
      }

      // 7) PODWÓJNE DNO / SZCZYT (wybicie linii szyi)
      if (PL.length >= 2) {
        const L2 = PL[PL.length - 1], L1 = PL[PL.length - 2], gap = L2.p - L1.p;
        if (gap >= o.dtMinGap && gap <= o.dtMaxGap && Math.abs(L2.price - L1.price) <= o.dtTolAtr * a &&
            i - (L2.p + o.k) <= o.dtRecent) {
          let neck = -Infinity, first = true;
          for (let j = L1.p; j <= L2.p; j++) neck = Math.max(neck, c[j].h);
          for (let j = L2.p; j <= i - 1; j++) if (c[j].c > neck) { first = false; break; }
          if (first && neck - Math.max(L1.price, L2.price) >= o.dtMinHeightAtr * a && b.c > neck && c[i - 1].c <= neck)
            push(i, 'doublebottom', 'long', { level: neck, atZone: true });
        }
      }
      if (PH.length >= 2) {
        const H2 = PH[PH.length - 1], H1 = PH[PH.length - 2], gap = H2.p - H1.p;
        if (gap >= o.dtMinGap && gap <= o.dtMaxGap && Math.abs(H2.price - H1.price) <= o.dtTolAtr * a &&
            i - (H2.p + o.k) <= o.dtRecent) {
          let neck = Infinity, first = true;
          for (let j = H1.p; j <= H2.p; j++) neck = Math.min(neck, c[j].l);
          for (let j = H2.p; j <= i - 1; j++) if (c[j].c < neck) { first = false; break; }
          if (first && Math.min(H1.price, H2.price) - neck >= o.dtMinHeightAtr * a && b.c < neck && c[i - 1].c >= neck)
            push(i, 'doubletop', 'short', { level: neck, atZone: true });
        }
      }
    }
    return { signals: out, atr: A, volMa: V };
  }

  // Złożenie świec na wyższy interwał (tylko kompletne), z indeksami pierwszej/ostatniej świecy bazowej
  function aggregate(c, factor) {
    if (c.length < 2) return [];
    const tf = c[1].t - c[0].t, bucketMs = tf * factor, out = [];
    let cur = null;
    for (let i = 0; i < c.length; i++) {
      const bk = Math.floor(c[i].t / bucketMs);
      if (!cur || cur.bk !== bk) {
        if (cur && cur.n === factor) out.push(cur);
        cur = { bk, t: bk * bucketMs, o: c[i].o, h: c[i].h, l: c[i].l, c: c[i].c, v: c[i].v || 0, first: i, last: i, n: 1 };
      } else {
        cur.h = Math.max(cur.h, c[i].h); cur.l = Math.min(cur.l, c[i].l); cur.c = c[i].c;
        cur.v += c[i].v || 0; cur.last = i; cur.n++;
      }
    }
    if (cur && cur.n === factor) out.push(cur);
    return out;
  }

  // Trend wyższego interwału na każdej świecy bazowej: +1 (zamknięcie HTF > EMA), -1, 0 (brak danych).
  // Używa wyłącznie zamkniętych świec HTF (last <= i).
  function htfBias(c, factor, emaN) {
    emaN = emaN || 50;
    const H = aggregate(c, factor), E = ema(H.map(x => x.c), emaN);
    const bias = new Int8Array(c.length);
    let k = -1;
    for (let i = 0; i < c.length; i++) {
      while (k + 1 < H.length && H[k + 1].last <= i) k++;
      if (k >= 0 && E[k] === E[k]) bias[i] = H[k].c > E[k] ? 1 : -1;
    }
    return bias;
  }

  return { DEF, atr, ema, sma, findPivots, detect, aggregate, htfBias };
});
