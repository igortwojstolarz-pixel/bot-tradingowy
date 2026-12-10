/* Testy detektorów: świece ręczne + brak zaglądania w przyszłość. Uruchom: node test.js */
'use strict';
const P = require('../patterns.js');
let fails = 0;
const ok = (cond, msg) => { console.log((cond ? 'OK   ' : 'FAIL ') + msg); if (!cond) fails++; };

// ścieżka cen (punkty zwrotne) -> świece; wick = 0,2
function path(points, step) {
  const c = []; let prev = points[0], t = Date.UTC(2024, 0, 1);
  for (let s = 1; s < points.length; s++) {
    const a = points[s - 1], b = points[s], n = Math.max(1, Math.round(Math.abs(b - a) / step));
    for (let j = 1; j <= n; j++) {
      const cl = a + (b - a) * j / n, o = prev;
      c.push({ t, o, h: Math.max(o, cl) + 0.2, l: Math.min(o, cl) - 0.2, c: cl, v: 1000 }); t += 4 * 3600e3; prev = cl;
    }
  }
  return c;
}
const bar = (c, o, h, l, cl) => c.push({ t: c[c.length - 1].t + 4 * 3600e3, o, h, l, c: cl, v: 1000 });
const has = (r, i, type, dir) => r.signals.some(s => s.i === i && s.type === type && s.dir === dir);

// baza: zakres z wyraźnym dołkiem 100 (pivot) i szczytem 112
const base = () => path([110, 100, 112, 104, 111, 105, 110, 106, 109], 1);

{ // SWEEP long: knot pod 99,8, zamknięcie nad
  const c = base(); bar(c, 107, 107.2, 98.5, 101); const r = P.detect(c);
  ok(has(r, c.length - 1, 'sweep', 'long'), 'sweep long wykryty');
}
{ // SWEEP short: knot nad szczytem 112,2 i zamknięcie pod
  const c = base(); bar(c, 108, 114, 107.8, 110); const r = P.detect(c);
  ok(has(r, c.length - 1, 'sweep', 'short'), 'sweep short wykryty');
}
{ // ODRZUCENIE swing low: dotyka ~100,3 bez przebicia, zielona, długi dolny knot
  const c = base(); bar(c, 104, 105.5, 100.0, 105); const r = P.detect(c);
  ok(has(r, c.length - 1, 'rejection', 'long'), 'odrzucenie swing low wykryte');
}
{ // MŁOT przy strefie
  const c = base(); bar(c, 105, 105.4, 100.5, 105.2); const r = P.detect(c);
  const s = r.signals.find(x => x.i === c.length - 1 && x.type === 'hammer' && x.dir === 'long');
  ok(!!s, 'młot (long) wykryty'); ok(s && s.atZone === true, 'młot przy swing low oznaczony atZone');
}
{ // MŁOT daleko od strefy: atZone=false
  const c = base(); bar(c, 109, 109.3, 107.3, 109.2); const r = P.detect(c);
  const s = r.signals.find(x => x.i === c.length - 1 && x.type === 'hammer' && x.dir === 'long');
  ok(!!s && s.atZone === false, 'młot w środku zakresu: atZone=false');
}
{ // OBJĘCIE long
  const c = base(); bar(c, 108, 108.1, 105.8, 106); bar(c, 105.8, 110.2, 105.7, 110); const r = P.detect(c);
  ok(has(r, c.length - 1, 'engulf', 'long'), 'objęcie hossy wykryte');
}
{ // FAKEY: matka, inside, wybicie góry i powrót do środka -> short
  const c = base(); bar(c, 106, 111, 105, 110); bar(c, 109, 110, 106, 108); bar(c, 108, 112, 107, 109.5); const r = P.detect(c);
  ok(has(r, c.length - 1, 'fakey', 'short'), 'fakey (short) wykryty');
}
{ // PODWÓJNE DNO: dwa dna ~100, szyja ~112, zamknięcie nad szyją
  const c = path([112, 100, 111, 100.2, 106], 1); c.length; bar(c, 106, 113.5, 105.5, 113);
  const r = P.detect(c); ok(r.signals.some(s => s.type === 'doublebottom' && s.i === c.length - 1), 'podwójne dno wykryte');
}
{ // BOS long w trendzie wzrostowym
  const c = path([100, 108, 103, 112, 106, 116, 110, 113], 1); bar(c, 113, 118, 112.8, 117.5); const r = P.detect(c);
  ok(r.signals.some(s => s.type === 'bos' && s.dir === 'long' && s.i === c.length - 1), 'BOS long wykryty');
}
{ // CHoCH long w trendzie spadkowym
  const c = path([120, 112, 116, 106, 110, 100, 104, 98, 102], 1); bar(c, 102, 106, 101.8, 105.5); const r = P.detect(c);
  ok(r.signals.some(s => s.type === 'choch' && s.dir === 'long' && s.i === c.length - 1), 'CHoCH long wykryty');
}
{ // BRAK ZAGLĄDANIA W PRZYSZŁOŚĆ: sygnały na prefiksie = sygnały na pełnych danych (i <= m)
  const rnd = (() => { let a = 7; return () => { a = (a * 1664525 + 1013904223) >>> 0; return a / 4294967296; }; })();
  const c = []; let p = 100, t = Date.UTC(2024, 0, 1);
  for (let i = 0; i < 1500; i++) { const o = p, cl = o * (1 + (rnd() - 0.5) * 0.04); c.push({ t, o, h: Math.max(o, cl) * (1 + rnd() * 0.01), l: Math.min(o, cl) * (1 - rnd() * 0.01), c: cl, v: 100 + rnd() * 50 }); p = cl; t += 4 * 3600e3; }
  const full = P.detect(c).signals, m = 900, pre = P.detect(c.slice(0, m + 1)).signals;
  const a = JSON.stringify(full.filter(s => s.i <= m)), b = JSON.stringify(pre);
  ok(a === b && pre.length > 5, `brak look-ahead: ${pre.length} sygnałów identycznych na prefiksie i na całości`);
  // HTF bias: zmiana tylko po zamknięciu świecy D1
  const bias = P.htfBias(c, 6, 50), bias2 = P.htfBias(c.slice(0, m + 1), 6, 50);
  let same = true; for (let i = 0; i <= m - 6; i++) if (bias[i] !== bias2[i]) same = false;
  ok(same, 'trend HTF bez zaglądania w przyszłość');
}
console.log(fails ? `\n${fails} TESTÓW NIE PRZESZŁO` : '\nWszystkie testy przeszły');
process.exit(fails ? 1 : 0);
