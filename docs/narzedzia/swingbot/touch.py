"""Wejście na dotknięciu strefy (bez CHoCH i bez potwierdzenia): pierwsze dotknięcie ważnej strefy swingu (te same strefy, ta sama ważność i filtr trendu co w silniku CHoCH),
wejście na otwarciu następnej świecy M15 (dla ostatniej zamkniętej: next_open), stop za dalszym brzegiem strefy albo za skrajnością świecy dotykającej, plus bufor.
every=True: sygnał na każdym dotknięciu (nowe dotknięcie = świeca sięga strefy, a poprzednia była w całości poza nią); nt = numer dotknięcia strefy.
Zwraca słowniki o tych samych polach co E.triggers, więc prowadzenie pozycji, ocena A/B/C i post mortem działają bez zmian."""
import numpy as np
from . import engine as E

def touch_triggers(m, ev, trend, buf=0.001, rmin=0.003, rmax=0.05, j_from=60, next_open=None, life=5760, tfset=('h1', 'h4'), step=E.MIN15, every=False, **_):
    T, O, Hh, L, C, V = m['t'], m['o'], m['h'], m['l'], m['c'], m['v']; n = len(T); H = E.H
    cs = np.concatenate([[0], np.cumsum(V)]); vma = np.full(n, np.nan)
    for j in range(20, n): vma[j] = (cs[j] - cs[j - 20]) / 20
    trr = np.maximum(Hh - L, np.maximum(abs(Hh - np.roll(C, 1)), abs(L - np.roll(C, 1)))); atr = np.full(n, np.nan)
    for j in range(15, n): atr[j] = trr[j - 14:j].mean()
    evs = sorted([e for e in ev if e[4] in tfset], key=lambda x: (x[0], x[1], x[2], x[3], x[4])); act = []; p = 0; out = []
    for j in range(j_from, n):
        while p < len(evs) and evs[p][0] <= T[j]:
            e = evs[p]; p += 1
            act.append(dict(typ=e[1], bot=e[2], top=e[3], tf=e[4], info=e[5], born=j, inside=False, nt=0))
        keep = []
        for z in act:
            if j - z['born'] > life: continue
            d = 1 if z['typ'] == 'G' else -1
            if d > 0:
                if C[j] < z['bot']: continue
                touch = L[j] <= z['top']
            else:
                if C[j] > z['top']: continue
                touch = Hh[j] >= z['bot']
            keep.append(z)
            was = z['inside']; z['inside'] = bool(touch)
            if not touch or (was if every else z['nt']): continue
            z['nt'] += 1
            if j + 1 < n: ent = O[j + 1]; t_ent = int(T[j + 1])
            elif next_open is not None: ent = float(next_open); t_ent = int(T[j] + step)
            else: continue
            base = min(L[j], z['bot']) if d > 0 else max(Hh[j], z['top'])
            stop = base * (1 - buf) if d > 0 else base * (1 + buf); risk = (ent - stop) * d
            if risk <= 0 or risk / ent < rmin or risk / ent > rmax: continue
            opp = [((w['bot'] - ent) if d > 0 else (ent - w['top'])) / risk for w in act if w['typ'] == ('R' if d > 0 else 'G') and (((w['bot'] - ent) if d > 0 else (ent - w['top'])) > 0)]
            zi = z['info']; tr_up = trend(t_ent); rng = Hh[j] - L[j]; body = (C[j] - O[j]) * d
            spike = bool(V[j] >= 2 * vma[j]); imp = bool(body >= 0.6 * rng and rng >= 1.2 * atr[j] and body > 0)
            out.append(dict(j=j, t=t_ent, d=d, tf=z['tf'], trend=int(tr_up == (d > 0)) if tr_up is not None else None, entry=float(ent), stop=float(stop), risk=risk / ent,
                            width=(z['top'] - z['bot']) / ent, ab=zi['ab'], share=zi['share'], srcrv=zi['rv'], age_h=(j - z['born']) * step / H, nt=z['nt'],
                            pen=((z['top'] - L[j]) if d > 0 else (Hh[j] - z['bot'])) / max(z['top'] - z['bot'], 1e-9), wait=0, vrat=float(V[j] / vma[j]),
                            body=body / max(rng, 1e-9), rngatr=float(rng / atr[j]), spike=int(spike), imp=int(imp), lvdist=0.0,
                            room=min(10.0, min(opp)) if opp else 10.0, hour=int((t_ent // H) % 24), dow=int((t_ent // 86400000 + 3) % 7), zbot=z['bot'], ztop=z['top']))
        act = keep
    return out
