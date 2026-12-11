"""Cechy order flow z kwadransów (handel z realnych transakcji) dla wyzwoleń CHoCH M15: delta i absorpcja w strefie w ostatnich 4 świecach M15 (z wyzwalającą)."""
import pickle, numpy as np
import m15_bt as mb
FP = pickle.load(open('/home/claude/skaner/fp_data/fp15_btc.pkl', 'rb')); BIN = 5.0
def bar(tms):
    h = int(tms // 3600000 * 3600000); q = int((tms - h) // 900000); e = FP.get(h)
    if e is None or 'miss' in e: return None
    return e[q]
def feats(x, nb=4):
    j = x['j']; d = x['d']; tot = bid = ask = zb = za = 0.0; per = []; miss = 0
    for b in range(j - nb + 1, j + 1):
        r = bar(int(mb.T[b]))
        if r is None: miss += 1; continue
        bins, bd, ak = r; lo = bins * BIN
        tb, ta = float(bd.sum()), float(ak.sum()); tot += tb + ta; bid += tb; ask += ta
        if d > 0: zb += float(bd[(lo + BIN) <= x['top']].sum()) + float(bd[(lo <= x['top']) & ((lo + BIN) > x['top'])].sum()) * 0.5
        else: za += float(ak[lo >= x['bot']].sum()) + float(ak[(lo < x['bot']) & ((lo + BIN) > x['bot'])].sum()) * 0.5
        per.append((tb, ta))
    out = dict(of_miss=miss)
    if miss > 1 or tot <= 0: out.update(dlt4=float('nan'), dlt1=float('nan'), zabs4=float('nan'), zshare4=float('nan'), zabs1=float('nan'), vol4=float('nan')); return out
    sgn = 1 if d > 0 else -1
    out['dlt4'] = sgn * (ask - bid) / tot
    tb, ta = per[-1]; out['dlt1'] = sgn * (ta - tb) / max(tb + ta, 1e-9) if (tb + ta) > 0 else float('nan')
    out['zabs4'] = (zb if d > 0 else za); out['zshare4'] = out['zabs4'] / tot; out['vol4'] = tot
    r = bar(int(mb.T[j]))
    if r is not None:
        bins, bd, ak = r; lo = bins * BIN
        out['zabs1'] = float(bd[lo + BIN <= x['top']].sum()) if d > 0 else float(ak[lo >= x['bot']].sum())
    else: out['zabs1'] = float('nan')
    return out
if __name__ == '__main__':
    T = pickle.load(open('trig.pkl', 'rb')); n = 0
    for x in T:
        x.update(feats(x))
        if x['of_miss'] == 0: n += 1
    pickle.dump(T, open('trig_of.pkl', 'wb')); print('wyzwoleń', len(T), 'z kompletnym order flow', n, '| z NaN', sum(1 for x in T if x['dlt4'] != x['dlt4']))
