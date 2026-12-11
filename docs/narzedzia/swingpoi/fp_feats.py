"""Dodaje do sig_table.pkl cechy order flow świecy sygnałowej (godzina H1, w której cena weszła w strefę i zamknęła się z powrotem)."""
import pickle, numpy as np
import fpzones as fz
from zones import H
T = pickle.load(open('sig_table.pkl', 'rb')); n = 0; out = []
for x in T:
    f = fz.FP.get(int(x['t']))
    if not f or 'bins' not in f: x.pop('dlt', None); out.append(x); continue
    px = f['bins'] * fz.BIN + fz.BIN / 2; bid, ask = f['bid'].astype(float), f['ask'].astype(float); tot = bid.sum() + ask.sum()
    m = (px >= x['bot']) & (px <= x['top'])
    x['dlt'] = float((ask.sum() - bid.sum()) / tot)                     # delta całej świecy (+ = przewaga kupujących agresorów)
    zt = bid[m].sum() + ask[m].sum()
    x['zvol'] = float(zt / tot)                                          # udział wolumenu świecy zrealizowany w strefie
    x['dlt_z'] = float((ask[m].sum() - bid[m].sum()) / zt) if zt > 0 else float('nan')   # delta w strefie
    x['absz'] = float((bid[m].sum() if x['d'] > 0 else ask[m].sum()) / tot)  # absorpcja w świecy sygnałowej: bid w strefie (long) / ask w strefie (short) jako udział wolumenu
    n += 1; out.append(x)
pickle.dump(out, open('sig_table.pkl', 'wb')); print('z cechami order flow', n, 'z', len(T))
