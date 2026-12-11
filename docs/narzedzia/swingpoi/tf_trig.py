"""Styl z zrzutów (ciasny stop ~0,5% tuż za strefą, niski interwał): strefy swingu H1/H4 (zasady użytkownika, 700 BTC) -> dotknięcie -> CHoCH na M5 (albo M1)
-> potwierdzenie (wolumen >= 2x MA20 albo impuls) -> wejście na otwarciu następnej świecy. Parametry ustalone przed uruchomieniem:
okno od dotknięcia 2 h, poziom CHoCH = ostatni fraktal (w=2) z ostatnich 4 h, stop 'zone' = za dalszym brzegiem strefy albo skrajnością od dotknięcia (dalsze z nich) lub 'low' = za skrajnością od dotknięcia,
bufor 0,05%, ryzyko 0,15–1,0% ceny, jedno wyzwolenie na epizod dotknięcia i na kierunek w ciągu 60 min, trzymanie maks. 72 h. Każde wyzwolenie liczone osobno (bez ograniczenia jednej pozycji)."""
import json, sys, pickle, numpy as np, datetime as dt
import m15_bt as mb, m15_trig as mt
TPS = (2, 3, 4, 5, 7, 9)
def load(g):
    m = np.array(json.load(open(f'tf_{g}.json')), float); return m[:, 0].astype(np.int64), m[:, 1], m[:, 2], m[:, 3], m[:, 4], m[:, 5]
def collect(mins, mode, buf=0.0005, rmin=0.0015, rmax=0.01):
    T, O, Hh, L, C, V = load(f'{mins}m'); n = len(T); M = mins * 60000
    W = 120 // mins; LB = 240 // mins; HOLD = 72 * 60 // mins
    shi = np.zeros(n, bool); slo = np.zeros(n, bool)
    shi[2:-2] = Hh[2:-2] > np.maximum.reduce([Hh[:-4], Hh[1:-3], Hh[3:-1], Hh[4:]]); slo[2:-2] = L[2:-2] < np.minimum.reduce([L[:-4], L[1:-3], L[3:-1], L[4:]])
    cs = np.concatenate([[0], np.cumsum(V)]); vma = np.full(n, np.nan); vma[20:] = (cs[20:n] - cs[:n - 20]) / 20
    pc = np.roll(C, 1); trr = np.maximum(Hh - L, np.maximum(abs(Hh - pc), abs(L - pc))); ctr = np.concatenate([[0], np.cumsum(trr)]); atr = np.full(n, np.nan); atr[15:] = (ctr[14:n - 1] - ctr[:n - 15]) / 14
    def outcome(j0, d, ent, stop, risk, tp):
        tpp = ent + d * tp * risk; end = min(n, j0 + HOLD)
        for q in range(j0, end):
            if (L[q] <= stop) if d > 0 else (Hh[q] >= stop): px = min(O[q], stop) if d > 0 else max(O[q], stop); return d * (px - ent) / risk, q
            if (Hh[q] >= tpp) if d > 0 else (L[q] <= tpp): return float(tp), q
        q = end - 1; return d * (C[q] - ent) / risk, q
    EV = mt.EV; act = []; p = 0; out = []; lastd = {1: -10**9, -1: -10**9}
    for j in range(60, n - 1):
        while p < len(EV) and EV[p][0] <= T[j]:
            e = EV[p]; p += 1; act.append(dict(typ=e[1], bot=e[2], top=e[3], tf=e[4], born=T[j], touch=-999, start=-999, ext=0.0, trig=True, nt=0))
        keep = []
        for z in act:
            if T[j] - z['born'] > 60 * 86400000: continue
            d = 1 if z['typ'] == 'G' else -1
            if d > 0:
                if C[j] < z['bot']: continue
                touch = L[j] <= z['top']
            else:
                if C[j] > z['top']: continue
                touch = Hh[j] >= z['bot']
            keep.append(z)
            if touch:
                if j - z['touch'] > W: z['start'] = j; z['ext'] = L[j] if d > 0 else Hh[j]; z['trig'] = False; z['nt'] += 1
                z['touch'] = j
            if z['touch'] >= 0 and j - z['touch'] <= W and not z['trig']:
                z['ext'] = min(z['ext'], L[j]) if d > 0 else max(z['ext'], Hh[j])
                ks = [k for k in range(j - LB, j - 1) if (shi[k] if d > 0 else slo[k])]
                if not ks: continue
                lv = Hh[ks[-1]] if d > 0 else L[ks[-1]]
                if not ((C[j] > lv and C[j - 1] <= lv) if d > 0 else (C[j] < lv and C[j - 1] >= lv)): continue
                rng = Hh[j] - L[j]; body = (C[j] - O[j]) * d
                if not (V[j] >= 2 * vma[j] or (body >= 0.6 * rng and rng >= 1.2 * atr[j] and body > 0)): continue
                z['trig'] = True
                if j - lastd[d] < 60 // mins: continue
                ent = O[j + 1]; base = z['ext'] if mode == 'low' else (min(z['ext'], z['bot']) if d > 0 else max(z['ext'], z['top']))
                stop = base * (1 - buf) if d > 0 else base * (1 + buf); risk = (ent - stop) * d
                if risk <= 0 or risk / ent < rmin or risk / ent > rmax: continue
                lastd[d] = j
                r = dict(j=j, t=int(T[j + 1]), d=d, tf=1 if z['tf'] == 'h4' else 0, trend=1 if mb.up_trend(T[j + 1]) == (d > 0) else 0, risk=risk / ent, nt=z['nt'], hour=int((T[j + 1] // 3600000) % 24))
                for tp in TPS:
                    g, q = outcome(j + 1, d, ent, stop, risk, tp); r[f'g{tp}'] = g; r[f'h{tp}'] = q - j
                out.append(r)
        act = keep
    return out
SPLIT = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
def net(x, tp, cost): return x[f'g{tp}'] - cost / x['risk'] - (0.0001 * x[f'h{tp}'] * 5 / 480 / x['risk'] if x['d'] > 0 else 0.0) * 0 - 0.0
def line(rows, tp, costs=(0.0, 0.0004, 0.001, 0.0018)):
    if not rows: return 'N0'
    w = np.mean([x[f'g{tp}'] >= tp - 1e-9 for x in rows]) * 100
    ms = [np.mean([net(x, tp, c) for x in rows]) for c in costs]; se = np.std([net(x, tp, 0.0004) for x in rows]) / np.sqrt(len(rows))
    return f'N{len(rows):4d} skut. {w:3.0f}% | R brutto {ms[0]:+.2f}, netto przy koszcie 0,04%: {ms[1]:+.2f} (t {ms[1]/se if se else 0:+.1f}), 0,10%: {ms[2]:+.2f}, 0,18%: {ms[3]:+.2f}'
def report(rows, title):
    print(f'\n##### {title}: wyzwoleń {len(rows)}, średnie ryzyko {np.mean([x["risk"] for x in rows])*100:.2f}%, z trendem H4: {sum(x["trend"] for x in rows)}')
    for tp in TPS:
        print(f' cel {tp}R wszystkie     :', line(rows, tp))
        tr = [x for x in rows if x['trend']]; print(f'        z trendem     :', line(tr, tp))
        a = [x for x in tr if x['t'] < SPLIT]; b = [x for x in tr if x['t'] >= SPLIT]; print(f'          I połowa    :', line(a, tp)); print(f'          II połowa   :', line(b, tp))
if __name__ == '__main__':
    mins = int(sys.argv[1]); mode = sys.argv[2]
    rows = collect(mins, mode); pickle.dump(rows, open(f'tf_trig_{mins}_{mode}.pkl', 'wb')); report(rows, f'M{mins}, stop {mode}')
