"""Wersja scalpingowa (bez order flow): strefy z świec M15, wyzwolenie CHoCH na M5. Czysta logika, ta sama dla odtworzenia historii i bota na żywo.
Strefa = swing M15 (fraktal z 2 świecami po każdej stronie) ze skokiem wolumenu (RV >= 2 wobec MA20), obszar knota jak w silniku swingowym.
Zamiast absorpcji z transakcji (nie ma jej dla M15 w całym roku) używamy kształtu świecy: strefa dolna (G) przy fraktalu dolnym, górna (R) przy fraktalu górnym.
Strefa jest znana dopiero po zamknięciu drugiej świecy po fraktalu (bez zaglądania w przyszłość)."""
import numpy as np
from . import engine as E

def zone_events(s, rv_min=2.0, group=5, w=2):
    """Zdarzenia stref z serii M15 (słownik tablic jak E.arrays): (czas dostępności, typ 'G'/'R', dół, góra, 'm15', info). Kolejne strefy tego samego typu w odstępie <= group świec są łączone."""
    rvv = E.rv(s); n = len(s['t']); ev = []; last = {'G': -99, 'R': -99}; lz = {}
    for i in range(max(20, w), n - w):
        if not (rvv[i] >= rv_min): continue
        lo_f = s['l'][i] < min(s['l'][i - 2], s['l'][i - 1], s['l'][i + 1], s['l'][i + 2])
        hi_f = s['h'][i] > max(s['h'][i - 2], s['h'][i - 1], s['h'][i + 1], s['h'][i + 2])
        if not (lo_f or hi_f): continue
        z = E.wick_zones(s, i)
        if not z: continue
        low, up, r = z; o, c = s['o'][i], s['c'][i]
        lw, uw = min(o, c) - s['l'][i], s['h'][i] - max(o, c)
        side = 'low' if (lo_f and not hi_f) or (lo_f and hi_f and lw >= uw) else 'high'
        typ, (zb, zt) = ('G', low) if side == 'low' else ('R', up)
        if i - last[typ] <= group and typ in lz: zb, zt = min(zb, lz[typ][0]), max(zt, lz[typ][1])
        last[typ] = i; lz[typ] = (zb, zt)
        ev.append((int(s['t'][i]) + (w + 1) * E.MIN15, typ, zb, zt, 'm15', dict(ab=0.0, share=0.0, rv=float(rvv[i]), k=0, other=0.0)))
    return ev

# parametry wyzwalacza ustalone przed testem (M5): okno 1 h od dotknięcia, poziom CHoCH z ostatnich 2 h, życie strefy 2 doby, ryzyko 0,15-1,0% ceny
TRG = dict(buf=0.001, stop_mode='low', rmin=0.0015, rmax=0.01, window=12, lookback=24, life=2 * 288, tfset=('m15',), step=E.MIN5)

def triggers(m5, ev, trend, next_open=None, **kw):
    p = dict(TRG); p.update(kw); return E.triggers(m5, ev, trend, next_open=next_open, **p)
