"""Tabela sygnałów odbicia (swing wg zasad użytkownika, 700 BTC, grupowanie 5) z cechami; zapis sig_table.pkl"""
import inspect, pickle, json, numpy as np
import bt, zones, fpzones as fz
from zones import H, arrays, resample, rv, wick_zones
from simk import sim_k
from bt2 import rows, inwin
import swing700 as sw
src = inspect.getsource(bt.build_signals).replace("sw=any(z['fam'] == 'sw' for z in zs),", "zinfo=[z['rvf'] for z in zs], zborn=[z['born'] for z in zs], ztouch=[z['touched'] for z in zs], sw=any(z['fam'] == 'sw' for z in zs),").replace('def build_signals', 'def build_signals3')
ns = dict(bt.__dict__); exec(src, ns); build3 = ns['build_signals3']
def marks_info(s, rvv, k, thr=700.0, group=5):
    ev = []; last = {'G': -99, 'R': -99}; lz = {}
    for i in range(20, len(s['t'])):
        if not (rvv[i] >= 2): continue
        z = wick_zones(s, i)
        if not z: continue
        low, up, r = z
        a = fz.absorb(s['t'][i], k, *low); b = fz.absorb(s['t'][i], k, *up)
        if a is None or b is None: continue
        bl, au = a[0], b[1]; ql, qu = bl >= thr, au >= thr
        if ql and qu:
            if abs(bl - au) < 1e-9: continue
            side = 'low' if bl > au else 'high'
        elif ql: side = 'low'
        elif qu: side = 'high'
        else: continue
        typ, (zb, zt), ab = ('G', low, bl) if side == 'low' else ('R', up, au)
        tot = sum(float(fz.FP[int(s['t'][i]) + j * H]['bid'].sum() + fz.FP[int(s['t'][i]) + j * H]['ask'].sum()) for j in range(k))
        if i - last[typ] <= group and typ in lz: zb, zt = min(zb, lz[typ][0]), max(zt, lz[typ][1])
        last[typ] = i; lz[typ] = (zb, zt)
        ev.append((s['t'][i] + k * H, typ, zb, zt, i, dict(ab=ab, share=ab / tot, rv=float(rvv[i]), k=k, other=(au if side == 'low' else bl) )))
    return ev
if __name__ == '__main__':
    e1 = marks_info(sw.s1, sw.R1, 1); e4 = marks_info(sw.s4, sw.R4, 4)
    ev = e1 + e4
    bt.poi_events = lambda s, rvv, rv_min=2.0, confirm=3: []
    bt.fractal_events = lambda s4_, rv4_, w=3: ev
    ns['poi_events'] = bt.poi_events; ns['fractal_events'] = bt.fractal_events
    s1, sg = build3('BTCUSDT', rows)
    sg = [g for g in sg if inwin(g['t'])]
    s1 = sw.s1; out = []
    for g in sg:
        r = {}
        for k in (1, 2, 3):
            t = sim_k(s1, [g], 0.001, 'tp' + str(k), False); r[k] = t[0] if t else None
        if r[2] is None: continue
        zi = g['zinfo']; ab = max(z['ab'] for z in zi); i = g['i']; o_, h_, l_, c_ = s1['o'], s1['h'], s1['l'], s1['c']
        zbest = max(zi, key=lambda z: z['ab'])
        out.append(dict(t=g['t'], i=i, d=g['d'], bot=g['bot'], top=g['top'], trend=g['trend'], risk=r[2]['risk'], R1=r[1]['R'] if r[1] else None, R2=r[2]['R'], R3=r[3]['R'] if r[3] else None,
                        ab=ab, share=zbest['share'], srcrv=zbest['rv'], tfk=zbest['k'], nz=len(zi), age=i - min(g['zborn']), touched=any(g['ztouch']),
                        sigrv=float(sw.R1[i]) if not np.isnan(sw.R1[i]) else np.nan, width=(g['top'] - g['bot']) / c_[i], clpos=(c_[i] - l_[i]) / max(h_[i] - l_[i], 1e-9), body=abs(c_[i] - o_[i]) / max(h_[i] - l_[i], 1e-9)))
    pickle.dump(out, open('sig_table.pkl', 'wb'))
    print('sygnałów w tabeli', len(out), '| long', sum(x['d'] > 0 for x in out), 'short', sum(x['d'] < 0 for x in out))
    hours = sorted({int(x['t']) for x in out})
    import os
    have = {h for h, v in fz.FP.items() if 'bins' in v}
    need = [h for h in hours if h not in fz.FP]
    json.dump(need, open('/home/claude/skaner/footprint/hours2.json', 'w')); print('godzin sygnałów', len(hours), 'do pobrania', len(need))
