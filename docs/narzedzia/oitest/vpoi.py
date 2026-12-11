"""Strefy z wolumenu (profil wolumenu 30 dni, świece 4H) i skok wolumenu świecy zdarzenia."""
import json, math, bisect
import numpy as np
_v = None
def vol():
    global _v
    if _v is None:
        _v = json.load(open('c4hv.json')); _v = {s: b for s, b in _v.items() if not isinstance(b, str)}
    return _v
BIN = math.log(1.01)
def feats_vp(e, look=180):
    bars = vol().get(e['sym'])
    if not bars: return None
    ts = [b[0] for b in bars]; j = bisect.bisect_left(ts, e['t0'])
    if j >= len(bars) or bars[j][0] != e['t0'] or j < 42: return None
    w = bars[max(0, j - look):j]
    prof = {}
    for t, o, h, l, c, v in w:
        if v <= 0 or l <= 0: continue
        a, b = int(math.floor(math.log(l) / BIN)), int(math.floor(math.log(h) / BIN))
        share = v / (b - a + 1)
        for k in range(a, b + 1): prof[k] = prof.get(k, 0) + share
    if not prof: return None
    poc_k = max(prof, key=prof.get); pmax = prof[poc_k]
    t, o, h, l, c, v = bars[j]
    ext_up = e['dir'] > 0; ext = h if ext_up else l
    kx = int(math.floor(math.log(ext) / BIN))
    near = lambda k0, r: max((prof.get(k, 0) for k in range(k0 - r, k0 + r + 1)), default=0)
    ma = np.mean([b[5] for b in bars[j - 20:j]])
    return dict(vr=v / ma if ma > 0 else None, poc_dist=abs(math.exp(poc_k * BIN) / ext - 1),
                hvn=near(kx, 2) / pmax,            # względny wolumen historyczny wokół skrajnej ceny świecy zdarzenia (±2 kosze = ±2%)
                above_poc=(c > math.exp(poc_k * BIN)))
