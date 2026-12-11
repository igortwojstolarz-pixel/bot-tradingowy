"""Wszystkie wyzwolenia CHoCH M15 (bez ograniczenia jednej pozycji i bez filtra trendu) z cechami; każde liczone osobno: stop za dołkiem od dotknięcia + 0,1%, wyniki dla celów 1R..7R. Zapis trig.pkl"""
import pickle, numpy as np, json
import m15_bt as mb
from m15_bt import T, O, Hh, L, C, V, n, shi, slo, vma, atr, up_trend, FUND8
import sig_table as st, swing700 as sw
EV = sorted([(e[0], e[1], e[2], e[3], 'h1', e[5]) for e in st.marks_info(sw.s1, sw.R1, 1)] + [(e[0], e[1], e[2], e[3], 'h4', e[5]) for e in st.marks_info(sw.s4, sw.R4, 4)], key=lambda x: (x[0], x[1], x[2], x[3], x[4]))
TPS = (1, 2, 3, 4, 5, 7)
def outcome(j0, d, ent, stop, risk, tp):
    tpp = ent + d * tp * risk; end = min(n, j0 + 960); q = j0
    while q < end:
        if (L[q] <= stop) if d > 0 else (Hh[q] >= stop): px = min(O[q], stop) if d > 0 else max(O[q], stop); return d * (px - ent) / risk, q
        if (Hh[q] >= tpp) if d > 0 else (L[q] <= tpp): return float(tp), q
        q += 1
    q = end - 1; return d * (C[q] - ent) / risk, q
def collect(buf=0.001):
    act = []; p = 0; out = []
    for j in range(60, n - 1):
        while p < len(EV) and EV[p][0] <= T[j]:
            e = EV[p]; p += 1
            act.append(dict(typ=e[1], bot=e[2], top=e[3], tf=e[4], info=e[5], born=j, touch=-999, start=-999, ext=0.0, trig=True, nt=0))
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
                if j - z['touch'] > 8: z['start'] = j; z['ext'] = L[j] if d > 0 else Hh[j]; z['trig'] = False; z['nt'] += 1
                z['touch'] = j
            if z['touch'] >= 0 and j - z['touch'] <= 8 and not z['trig']:
                z['ext'] = min(z['ext'], L[j]) if d > 0 else max(z['ext'], Hh[j])
                ks = [k for k in range(j - 16, j - 1) if (shi[k] if d > 0 else slo[k])]
                if not ks: continue
                lv = Hh[ks[-1]] if d > 0 else L[ks[-1]]
                if not ((C[j] > lv and C[j - 1] <= lv) if d > 0 else (C[j] < lv and C[j - 1] >= lv)): continue
                rng = Hh[j] - L[j]; body = (C[j] - O[j]) * d
                spike = V[j] >= 2 * vma[j]; imp = body >= 0.6 * rng and rng >= 1.2 * atr[j] and body > 0
                if not (spike or imp): continue
                z['trig'] = True
                ent = O[j + 1]; base = z['ext']; stop = base * (1 - buf) if d > 0 else base * (1 + buf); risk = (ent - stop) * d
                if risk <= 0 or risk / ent < 0.003 or risk / ent > 0.05: continue
                opp = [((w['bot'] - ent) if d > 0 else (ent - w['top'])) / risk for w in act if w['typ'] == ('R' if d > 0 else 'G') and (((w['bot'] - ent) if d > 0 else (ent - w['top'])) > 0)]
                zi = z['info']; width = (z['top'] - z['bot']) / ent
                pen = ((z['top'] - z['ext']) if d > 0 else (z['ext'] - z['bot'])) / max(z['top'] - z['bot'], 1e-9)
                r = dict(j=j, t=int(T[j + 1]), d=d, tf=1 if z['tf'] == 'h4' else 0, trend=1 if up_trend(T[j + 1]) == (d > 0) else 0, risk=risk / ent, width=width, ab=zi['ab'], share=zi['share'], srcrv=zi['rv'],
                         age=(j - z['born']) / 4.0, nt=z['nt'], pen=pen, wait=j - z['start'], vrat=V[j] / vma[j], body=body / max(rng, 1e-9), rngatr=rng / atr[j], spike=int(spike), imp=int(imp),
                         lvdist=((C[j] - lv) * d) / risk, room=min(10.0, min(opp)) if opp else 10.0, hour=int((T[j + 1] // 3600000) % 24), dow=int((T[j + 1] // 86400000 + 3) % 7), start=int(z['start']), bot=z['bot'], top=z['top'])
                for tp in TPS:
                    g, q = outcome(j + 1, d, ent, stop, risk, tp); r[f'g{tp}'] = g; r[f'h{tp}'] = q - j
                out.append(r)
        act = keep
    return out
if __name__ == '__main__':
    tr = collect(); pickle.dump(tr, open('trig.pkl', 'wb'))
    import datetime as dt
    SPLIT = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
    print('wyzwoleń', len(tr), '| I połowa', sum(x['t'] < SPLIT for x in tr), 'II połowa', sum(x['t'] >= SPLIT for x in tr), '| z trendem H4', sum(x['trend'] for x in tr))
    for tp in TPS:
        w = np.mean([x[f'g{tp}'] >= tp - 1e-9 for x in tr]) * 100; wt = np.mean([x[f'g{tp}'] >= tp - 1e-9 for x in tr if x['trend']]) * 100; wn = np.mean([x[f'g{tp}'] >= tp - 1e-9 for x in tr if not x['trend']]) * 100
        print(f'cel {tp}R: skuteczność wszystkie {w:.0f}%, z trendem {wt:.0f}%, bez trendu {wn:.0f}%')
    hrs = set()
    for x in tr:
        for b in range(x['start'], x['j'] + 1): hrs.add(int(mb.T[b] // 3600000 * 3600000))
    json.dump(sorted(hrs), open('/home/claude/skaner/footprint/hours3.json', 'w')); print('godzin do pobrania (cały zakres od dotknięcia do wyzwolenia):', len(hrs))
