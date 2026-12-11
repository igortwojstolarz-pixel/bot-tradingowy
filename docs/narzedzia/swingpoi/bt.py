import json, sys, pickle, numpy as np
from zones import *
COST = 0.0018          # prowizje 0,12% + poślizg 0,06% (round trip, liczone od pozycji)
FUND8 = 0.0001         # funding long płaci 0,01%/8h (zachowawczo; short nie dostaje nic)
def build_signals(sym, rows):
    s1 = arrays(rows); s4 = resample(s1, 4); rv1 = rv(s1); rv4 = rv(s4)
    ev = []
    for e in poi_events(s1, rv1): ev.append((e[0], 'poi', 'h1', e[1], e[2], e[3], e[5], False))
    for e in poi_events(s4, rv4): ev.append((e[0], 'poi', 'h4', e[1], e[2], e[3], e[5], False))
    for e in fractal_events(s4, rv4): ev.append((e[0], 'sw', 'h4', e[1], e[2], e[3], 0.0, e[5]))
    ev.sort(key=lambda x: x[0])
    # trend EMA50 H4
    c4 = s4['c']; ema = np.zeros(len(c4)); a = 2 / 51
    for k in range(len(c4)): ema[k] = c4[k] if k == 0 else ema[k - 1] + a * (c4[k] - ema[k - 1])
    idx4 = {int(t): k for k, t in enumerate(s4['t'])}
    t1, o, h, l, c = s1['t'], s1['o'], s1['h'], s1['l'], s1['c']; n = len(t1)
    act = []; p = 0; sigs = []
    for i in range(60, n - 1):
        t_open = int(t1[i])
        while p < len(ev) and ev[p][0] <= t_open:
            tav, fam, tf, typ, zb, zt, rvx, rvf = ev[p]; p += 1
            if fam == 'poi':
                for z in act:
                    if z['fam'] == 'poi' and z['tf'] == tf and z['typ'] == typ and zb <= z['top'] and zt >= z['bot']:
                        z['bot'] = min(z['bot'], zb); z['top'] = max(z['top'], zt); z['n'] += 1; z['rv'] = max(z['rv'], rvx); break
                else: act.append(dict(fam=fam, tf=tf, typ=typ, bot=zb, top=zt, n=1, rv=rvx, rvf=False, born=i, touched=False, last=-999))
            else: act.append(dict(fam=fam, tf=tf, typ=typ, bot=zb, top=zt, n=1, rv=0.0, rvf=rvf, born=i, touched=False, last=-999))
        L, S = [], []; keep = []
        for z in act:
            if i - z['born'] > 1440: continue
            if z['typ'] == 'G':
                if c[i] < z['bot']: continue                    # unieważniona
                if l[i] <= z['top']:
                    if c[i] > z['top'] and i - z['last'] > 24: L.append(dict(z, first=not z['touched'])); z['last'] = i
                    z['touched'] = True
            else:
                if c[i] > z['top']: continue
                if h[i] >= z['bot']:
                    if c[i] < z['bot'] and i - z['last'] > 24: S.append(dict(z, first=not z['touched'])); z['last'] = i
                    z['touched'] = True
            keep.append(z)
        act = keep
        if bool(L) == bool(S): continue
        zs, d = (L, 1) if L else (S, -1)
        k4 = idx4.get((t_open + H) // (4 * H) * 4 * H - 4 * H)
        if k4 is None: continue
        up = c4[k4] > ema[k4]
        sigs.append(dict(sym=sym, i=i, t=t_open, d=d, bot=min(z['bot'] for z in zs), top=max(z['top'] for z in zs),
                         sw=any(z['fam'] == 'sw' for z in zs), swrv=any(z['fam'] == 'sw' and z['rvf'] for z in zs),
                         poi=any(z['fam'] == 'poi' for z in zs), poin=max([z['n'] for z in zs if z['fam'] == 'poi'] or [0]),
                         poirv3=any(z['fam'] == 'poi' and z['rv'] >= 3 for z in zs), poih4=any(z['fam'] == 'poi' and z['tf'] == 'h4' for z in zs),
                         first=any(z['first'] for z in zs), trend=(up if d > 0 else (not up))))
    return s1, sigs
def simulate(s1, sigs, buf, mgmt, mirror=False):
    o, h, l, c = s1['o'], s1['h'], s1['l'], s1['c']; n = len(o); out = []; free = -1
    kfin = {'tp2': 2, 'tp3': 3, 'half': 3}[mgmt]
    for g in sigs:
        i = g['i']
        if i + 1 <= free: continue
        ent = o[i + 1]
        stop0 = min(g['bot'], l[i]) * (1 - buf) if g['d'] > 0 else max(g['top'], h[i]) * (1 + buf)
        risk = abs(ent - stop0)
        if risk / ent < 0.003 or risk / ent > 0.05: continue
        d = -g['d'] if mirror else g['d']
        stop = ent - d * risk; tpf = ent + d * kfin * risk; tp1 = ent + d * risk
        size = 1.0; real = 0.0; stage = 0; cur = stop; end = min(n, i + 1 + 240); j = i + 1; done = False
        while j < end:
            hi, lo, op = h[j], l[j], o[j]
            if (lo <= cur) if d > 0 else (hi >= cur):
                px = min(op, cur) if d > 0 else max(op, cur)
                real += size * d * (px - ent) / risk; size = 0; done = True; break
            if mgmt == 'half' and stage == 0 and ((hi >= tp1) if d > 0 else (lo <= tp1)):
                real += 0.5; size = 0.5; stage = 1; cur = ent
                if (lo <= cur) if d > 0 else (hi >= cur): size = 0; done = True; break      # BE w tej samej świecy: zakładam wybicie BE
            if (hi >= tpf) if d > 0 else (lo <= tpf):
                real += size * kfin; size = 0; done = True; break
            j += 1
        if not done:
            j = end - 1; real += size * d * (c[j] - ent) / risk
        hold = j - i
        cost = COST * ent / risk
        fund = (FUND8 * hold / 8 * ent / risk) if d > 0 else 0.0
        out.append(dict(sym=g['sym'], t=g['t'], R=real - cost - fund, gross=real, d=d, risk=risk / ent, hold=hold, g=g))
        free = j
    return out
