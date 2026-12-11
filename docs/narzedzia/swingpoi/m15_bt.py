"""Wejście wg procedury Węża v2.0 na BTC: strefa swingu (zasady użytkownika, 700 BTC) -> dotknięcie strefy -> CHoCH na M15 (zamknięcie powyżej/poniżej ostatniego
zatwierdzonego swingu M15 w ciągu 16 świec) w ciągu 8 świec od dotknięcia -> potwierdzenie (wolumen M15 >= 2x MA20 albo świeca impulsowa: korpus >= 60% zakresu i zakres >= 1,2 ATR14)
-> wejście na otwarciu następnej świecy M15. Stop: za skrajnością od dotknięcia ('low') albo za skrajnością strefy ('zone'), bufor 0,1% lub 0,5%. Cele 1R, 2R, 3R, 5R. Jedna pozycja naraz."""
import json, sys, numpy as np
import sig_table as st, swing700 as sw
from zones import H
M = 900_000
m = np.array(json.load(open('m15.json')), float)
T = m[:, 0].astype(np.int64); O, Hh, L, C, V = m[:, 1], m[:, 2], m[:, 3], m[:, 4], m[:, 5]; n = len(T)
shi = np.zeros(n, bool); slo = np.zeros(n, bool)
for k in range(2, n - 2):
    shi[k] = Hh[k] > max(Hh[k - 2], Hh[k - 1], Hh[k + 1], Hh[k + 2]); slo[k] = L[k] < min(L[k - 2], L[k - 1], L[k + 1], L[k + 2])
cs = np.concatenate([[0], np.cumsum(V)]); vma = np.full(n, np.nan)
for j in range(20, n): vma[j] = (cs[j] - cs[j - 20]) / 20
trr = np.maximum(Hh - L, np.maximum(abs(Hh - np.roll(C, 1)), abs(L - np.roll(C, 1)))); atr = np.full(n, np.nan)
for j in range(15, n): atr[j] = trr[j - 14:j].mean()
t4, c4 = sw.s4['t'], sw.s4['c']; ema = np.zeros(len(c4)); a = 2 / 51
for k in range(len(c4)): ema[k] = c4[k] if k == 0 else ema[k - 1] + a * (c4[k] - ema[k - 1])
t4end = t4 + 4 * H
def up_trend(t):
    k = int(np.searchsorted(t4end, t, side='right')) - 1
    return bool(c4[k] > ema[k]) if k >= 0 else None
EV = sorted([(e[0], e[1], e[2], e[3], 'h1') for e in st.marks_info(sw.s1, sw.R1, 1)] + [(e[0], e[1], e[2], e[3], 'h4') for e in st.marks_info(sw.s4, sw.R4, 4)])
FUND8 = 0.0001
def run(tfset, buf, stop_mode, tp, trend, conf=True, room=0):
    act = []; p = 0; free = -1; out = []; skipped = 0
    for j in range(60, n - 1):
        while p < len(EV) and EV[p][0] <= T[j]:
            e = EV[p]; p += 1
            if e[4] in tfset: act.append(dict(typ=e[1], bot=e[2], top=e[3], tf=e[4], born=j, touch=-999, start=-999, ext=0.0, trig=True))
        keep = []
        for z in act:
            if j - z['born'] > 5760: continue
            d = 1 if z['typ'] == 'G' else -1
            if d > 0:
                if C[j] < z['bot']: continue
                touch = L[j] <= z['top']
            else:
                if C[j] > z['top']: continue
                touch = Hh[j] >= z['bot']
            keep.append(z)
            if touch:
                if j - z['touch'] > 8: z['start'] = j; z['ext'] = L[j] if d > 0 else Hh[j]; z['trig'] = False
                z['touch'] = j
            if z['touch'] >= 0 and j - z['touch'] <= 8 and not z['trig']:
                z['ext'] = min(z['ext'], L[j]) if d > 0 else max(z['ext'], Hh[j])
                ks = [k for k in range(j - 16, j - 1) if (shi[k] if d > 0 else slo[k])]
                if not ks: continue
                lv = Hh[ks[-1]] if d > 0 else L[ks[-1]]
                brk = (C[j] > lv and C[j - 1] <= lv) if d > 0 else (C[j] < lv and C[j - 1] >= lv)
                if not brk: continue
                rng = Hh[j] - L[j]; body = (C[j] - O[j]) * d
                ok = (V[j] >= 2 * vma[j]) or (body >= 0.6 * rng and rng >= 1.2 * atr[j] and body > 0)
                if conf and not ok: continue
                z['trig'] = True
                if j + 1 <= free: continue
                tr_up = up_trend(T[j + 1])
                if trend and tr_up is not None and (tr_up != (d > 0)): continue
                ent = O[j + 1]
                base = z['ext'] if stop_mode == 'low' else (min(z['ext'], z['bot']) if d > 0 else max(z['ext'], z['top']))
                stop = base * (1 - buf) if d > 0 else base * (1 + buf)
                risk = (ent - stop) * d
                if risk <= 0 or risk / ent < 0.003 or risk / ent > 0.05: skipped += 1; continue
                if room and any((w['typ'] == ('R' if d > 0 else 'G')) and ((w['bot'] > ent and w['bot'] < ent + room * risk) if d > 0 else (w['top'] < ent and w['top'] > ent - room * risk)) for w in act): skipped += 1; continue   # na drodze do celu jest przeciwna strefa
                tpp = ent + d * tp * risk; end = min(n, j + 1 + 960); q = j + 1; res = None
                while q < end:
                    if (L[q] <= stop) if d > 0 else (Hh[q] >= stop):
                        px = min(O[q], stop) if d > 0 else max(O[q], stop); res = d * (px - ent) / risk; break
                    if (Hh[q] >= tpp) if d > 0 else (L[q] <= tpp): res = float(tp); break
                    q += 1
                if res is None: q = end - 1; res = d * (C[q] - ent) / risk
                out.append(dict(t=int(T[j + 1]), d=d, gross=res, risk=risk / ent, hold=q - j, tf=z['tf'], tp=tp))
                free = q
        act = keep
    return out, skipped
def net(tr, c):
    return np.array([x['gross'] - c / x['risk'] - (FUND8 * x['hold'] / 32 / x['risk'] if x['d'] > 0 else 0.0) for x in tr])
def summ(tr, c=0.0018):
    if len(tr) < 5: return None
    R = net(tr, c); wk = np.array([x['t'] // (7 * 86400000) for x in tr]); mu = R.mean(); u = R - mu
    se = np.sqrt(sum(u[wk == w].sum() ** 2 for w in np.unique(wk))) / len(R)
    return dict(n=len(R), net=mu, gross=np.mean([x['gross'] for x in tr]), t=mu / se if se > 0 else 0, reach=np.mean([x['gross'] >= x['tp'] - 1e-9 for x in tr]) * 100, risk=np.mean([x['risk'] for x in tr]) * 100)
def fmt(s): return '  -  ' if not s else f"N{s['n']:4d} {s['net']:+.2f}R (brutto {s['gross']:+.2f}) t{s['t']:+4.1f} cel {s['reach']:3.0f}% ryz. {s['risk']:.2f}%"
if __name__ == '__main__':
    import time; t0 = time.time()
    tr, sk = run({'h1', 'h4'}, 0.001, 'low', 2, False)
    print('test jednej konfiguracji', len(tr), 'transakcji, pominięte (ryzyko poza 0,3–5%)', sk, round(time.time() - t0, 1), 's'); print(fmt(summ(tr)), '| koszt 0,10%:', fmt(summ(tr, 0.001)))
