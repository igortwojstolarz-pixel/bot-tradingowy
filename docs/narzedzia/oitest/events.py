"""Zdarzenia: świece 4H z ruchem >= TH (pompa / zrzut) na altcoinach Bitget. Tylko liczenie zdarzeń i wyników w przód z cen."""
import json, sys, random, datetime as dt
H = 3600_000
def ms(s): return int(dt.datetime.strptime(s, '%Y-%m-%d %H:%M').replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
START = ms('2025-12-28 00:00')
GAPS = [(ms('2026-01-28 03:00'), ms('2026-01-28 18:00')), (ms('2026-02-04 07:00'), ms('2026-02-14 19:00')),
        (ms('2026-04-10 10:00'), ms('2026-04-11 09:00'))]
def in_gap(t0):
    a, b = t0 - H, t0 + 4 * H
    return any(a < ge and b > gs for gs, ge in GAPS)

def build(th, c4h=None, majors=('BTCUSDT', 'ETHUSDT')):
    c4h = c4h or json.load(open('c4h.json'))
    btc = {b[0]: b for b in c4h['BTCUSDT']}
    ev = []
    for sym, bars in c4h.items():
        if isinstance(bars, str) or sym in majors: continue
        last = {1: -99, -1: -99}
        for i, (t, o, h, l, c) in enumerate(bars):
            if i < 42 or i + 12 >= len(bars): continue          # min. 7 dni historii, 48 h w przód
            if bars[i][0] - bars[i - 1][0] != 4 * H: continue
            r = c / o - 1
            if abs(r) < th: continue
            d = 1 if r > 0 else -1
            if i - last[d] <= 6: last[d] = i; continue           # cooldown 24 h dla tego samego kierunku
            last[d] = i
            if t < START or in_gap(t): continue
            e = dict(sym=sym, i=i, t0=t, dir=d, ret=r, entry=bars[i + 1][1])
            ok = True
            for k in (1, 3, 6, 12):
                tb = bars[i + k]
                if tb[0] != t + k * 4 * H: ok = False; break
                e[f'f{k}'] = tb[4] / bars[i + 1][1] - 1
                bt0, bt1 = btc.get(bars[i + 1][0]), btc.get(tb[0])
                if not bt0 or not bt1: ok = False; break
                e[f'b{k}'] = bt1[4] / bt0[1] - 1
            if ok: ev.append(e)
    return ev

if __name__ == '__main__':
    c4h = json.load(open('c4h.json'))
    print('symbols', len(c4h), 'err', sum(isinstance(v, str) for v in c4h.values()))
    for th in (0.06, 0.08, 0.10, 0.12, 0.15, 0.20):
        ev = build(th, c4h)
        print(f'TH {th:.2f}: zdarzeń {len(ev)} (pompy {sum(e["dir"]>0 for e in ev)}, zrzuty {sum(e["dir"]<0 for e in ev)})')
