"""Sprawdza, że silnik bota (nlbot.engine) daje te same wyniki co testy (newperp_exit.sim) na tych samych 154 kontraktach.
Uruchom: python3 check_bot_vs_backtest.py > results_bot_check.txt"""
import sys, os, statistics as st
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nlbot.engine import load_config
from nlbot.replay import replay
src = open('newperp_exit.py').read(); cut = src.index('sel = [c for c in coins')
g = {}; exec(compile(src[:cut], 'h', 'exec'), g)
sel = [c for c in g['coins'] if c['newlist']]; V = {v.name[0]: v for v in g['VARS']}
cases = {'A': 'bots/bitget_short_a.json', 'H': 'bots/bitget_short_trail15.json', 'J': 'bots/bitget_short_tp1_be.json'}
print('Bot (nlbot.engine, replay, reguła hindsight) kontra test (newperp_exit.sim), stop 10%, wejście +24 h, bez funding\n')
for k, path in cases.items():
    cfg = load_config(path)
    mine = {r['sym']: r for r in replay(cfg, '/tmp/perp_contracts.json', '/tmp/spot_usdt.json', 'data/perpnew', 'hindsight')}
    ref = {}
    for d in sel:
        r = g['sim'](d, g['DAY'], cfg.stop, V[k])
        if r: ref[d['sym']] = r
    common = set(mine) & set(ref)
    diffs = [abs(mine[s]['ret'] - ref[s]['ret']) for s in common]
    kinds = sum(1 for s in common if mine[s]['kind'] != ref[s]['kind'])
    print(f"wariant {k} ({cfg.name}): bot n={len(mine)} średnia {st.mean(r['ret'] for r in mine.values()):+.2f}%; test n={len(ref)} średnia {st.mean(r['ret'] for r in ref.values()):+.2f}%; "
          f"wspólne {len(common)}, max różnica {max(diffs):.6f} pp, inne rodzaje wyjścia {kinds}, tylko w bocie {len(set(mine)-set(ref))}, tylko w teście {len(set(ref)-set(mine))}")
