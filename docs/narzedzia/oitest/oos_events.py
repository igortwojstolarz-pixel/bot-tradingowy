"""Zdarzenia 10–15% w 4H (nie 15%+), niezależne od próby głównej: bez zdarzeń tego samego symbolu i kierunku w ciągu 24 h od zdarzenia >=15%."""
import random
from events import build, H
def oos(seed=2, n_pump=600, n_dump=250):
    ev15 = build(0.15); idx = {}
    for e in ev15: idx.setdefault((e['sym'], e['dir']), []).append(e['t0'])
    ev = [e for e in build(0.10) if abs(e['ret']) < 0.15 and not any(abs(e['t0'] - t) <= 24 * H for t in idx.get((e['sym'], e['dir']), []))]
    p = [e for e in ev if e['dir'] > 0]; d = [e for e in ev if e['dir'] < 0]
    r = random.Random(seed); r.shuffle(p); r.shuffle(d)
    return p, d, p[:n_pump], d[:n_dump]
if __name__ == '__main__':
    p, d, sp, sd = oos(); print('dostępne pompy', len(p), 'zrzuty', len(d), 'próbka', len(sp), len(sd))
