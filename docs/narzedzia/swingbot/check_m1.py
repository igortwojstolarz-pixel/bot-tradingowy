"""Sprawdzenie prowadzenia pozycji na świecach M1 względem M15 (publiczne dane Bitget z ostatnich dni, bez kluczy).
Losowe pozycje (kierunek, wejście na otwarciu świecy M15, stop 0,3–2,5%, warianty a, b, b2, c) prowadzone dwiema ścieżkami: po M15 i po M1.
Oczekiwanie: ta sama przyczyna wyjścia i ten sam wynik w R, poza świecami M15, w których padły i stop, i cel (M15 zakłada stop pierwszy, M1 widzi prawdziwą kolejność).
Uruchamianie: PYTHONPATH=<narzedzia> python3 swingbot/check_m1.py [liczba_dni=6] [liczba_pozycji=400]"""
import sys, os, time, random, copy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from nlbot.exchanges import get_exchange, RateLimiter
from swingbot import engine as E
from swingbot.data import Feed, MIN, HOUR
from swingbot.runner import DEFAULTS

VAR = {'a': dict(tp1_r=None, tp2_r=4), 'b': dict(tp1_r=2, tp2_r=7, after='orig'), 'b2': dict(tp1_r=2, tp2_r=7, after='trail_h1'), 'c': dict(tp1_r=1, tp2_r=20, after='trail_h1')}

def agg(m1, k):
    out = []; step = k * MIN; d = {r[0]: r for r in m1}
    t = (m1[0][0] // step + 1) * step
    while t + step <= m1[-1][0] + MIN:
        rows = [d.get(t + i * MIN) for i in range(k)]
        if all(rows): out.append((t, rows[0][1], max(r[2] for r in rows), min(r[3] for r in rows), rows[-1][4], sum(r[5] for r in rows)))
        t += step
    return out

if __name__ == '__main__':
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 6; n_pos = int(sys.argv[2]) if len(sys.argv) > 2 else 400
    ex = get_exchange('bitget'); ex.lim = RateLimiter(8); feed = Feed(ex); now = int(time.time() * 1000); t_to = now // HOUR * HOUR
    m1 = feed.candles('1m', t_to - days * 24 * HOUR, t_to); h1 = feed.candles('1H', t_to - (days + 6) * 24 * HOUR, t_to)
    m15 = agg(m1, 15); s1 = E.arrays(h1)
    print(f'świece: M1 {len(m1)}, M15 {len(m15)} (z agregacji M1), H1 {len(h1)}')
    # kontrola: agregacja M1 zgadza się ze świecami M15 z giełdy
    ex15 = {r[0]: r for r in feed.candles('15m', m15[0][0], m15[-1][0] + 15 * MIN)}
    bad = sum(1 for r in m15 if r[0] in ex15 and (abs(r[2] - ex15[r[0]][2]) > 0.2 or abs(r[3] - ex15[r[0]][3]) > 0.2)); print(f'agregacja M1 vs M15 giełdy: różnych świec (high/low > 0,2 USD) {bad} z {len(m15)}')
    rnd = random.Random(7); res = {k: [] for k in VAR}; ties = 0; n = 0
    for _ in range(n_pos):
        i = rnd.randrange(0, len(m15) - 60); d = rnd.choice([1, -1]); risk = rnd.uniform(0.003, 0.025); ent = m15[i][1]; stop = ent * (1 - d * risk); t0 = m15[i][0]
        for name, kw in VAR.items():
            cfg = dict(DEFAULTS); cfg.update(kw); cfg['trail_buf'] = 0.005; trig = dict(d=d, risk=risk, entry=ent, stop=stop, t=t0, spike=False)
            p15 = E.new_position(cfg, trig, 1000.0); p1 = copy.deepcopy(p15)
            E.advance(cfg, p15, [r for r in m15 if r[0] >= t0], s1, E.MIN15)
            E.advance(cfg, p1, [r for r in m1 if r[0] >= t0], s1, MIN)
            if p15['closed'] or p1['closed']:
                g15 = E.result_r(cfg, p15)[1] if p15['closed'] else None; g1 = E.result_r(cfg, p1)[1] if p1['closed'] else None
                res[name].append((p15['kind'], p1['kind'], g15, g1, p15['exit_t'], p1['exit_t']))
    for name, rows in res.items():
        both = [r for r in rows if r[2] is not None and r[3] is not None]; same = [r for r in both if r[0] == r[1] and abs(r[2] - r[3]) < 1e-9]
        diff = [r for r in both if not (r[0] == r[1] and abs(r[2] - r[3]) < 1e-9)]
        # wyjście M1 nie później niż M15 (M15 zapisuje czas końca świecy)
        late = sum(1 for r in both if r[5] > r[4]); print(f'{name:3s}: pozycji zamkniętych w obu ścieżkach {len(both)}, identycznych {len(same)}, różnych {len(diff)}, wyjście M1 później niż M15: {late}')
        for r in diff[:6]: print('      różnica: M15', r[0], None if r[2] is None else round(r[2], 3), '| M1', r[1], None if r[3] is None else round(r[3], 3))
        if both: print(f'      średnia R netto: M15 {sum(r[2] for r in both) / len(both):+.3f}, M1 {sum(r[3] for r in both) / len(both):+.3f}')
