#!/usr/bin/env python3
"""python3 run_replay.py bots/bitget_short_a.json [--rule hindsight|strict|allow_no_spot_yet] [--data data/perpnew]
 --contracts /tmp/perp_contracts.json --spot /tmp/spot_usdt.json"""
import sys, os, argparse, statistics as st
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nlbot.engine import load_config
from nlbot.replay import replay
ap = argparse.ArgumentParser(); ap.add_argument('config'); ap.add_argument('--rule'); ap.add_argument('--data', default='data/perpnew')
ap.add_argument('--contracts', default='/tmp/perp_contracts.json'); ap.add_argument('--spot', default='/tmp/spot_usdt.json')
a = ap.parse_args(); cfg = load_config(a.config)
rows = replay(cfg, a.contracts, a.spot, a.data, a.rule)
def line(name, r):
    if not r: print(f'  {name:42s} n=0'); return
    x = [q['ret'] for q in r]
    print(f"  {name:42s} n={len(r):3d} średnia {st.mean(x):+6.1f}% mediana {st.median(x):+6.1f}% zysk>0 {100*sum(1 for v in x if v>0)/len(x):3.0f}%")
print(f'{cfg.name}: reguła listingu "{a.rule or cfg.spot_rule}", koszty wliczone, funding NIE wliczony')
line('wszystkie', rows)
for g in sorted({q['group'] for q in rows}): line(f'grupa przy wejściu: {g}', [q for q in rows if q['group'] == g])
