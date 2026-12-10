#!/usr/bin/env python3
"""Uruchamia jeden lub wiele botów papierowych naraz.
  python3 run_bots.py --bots bots --out out --once          # jeden przebieg wszystkich włączonych botów (równolegle)
  python3 run_bots.py --bots bots --out out --loop 300      # co 5 minut, aż do przerwania
  python3 run_bots.py --bots bots/bitget_short_a.json --out out --once   # tylko jeden bot
  python3 run_bots.py --bots bots --out out --status
Boty mają osobne katalogi stanu i blokady (ten sam bot nie uruchomi się dwa razy naraz), a wspólny limiter i cache
zapytań na giełdę chronią API."""
import sys, os, glob, time, argparse
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nlbot.engine import load_config
from nlbot.runner import Bot

def load_bots(path, out):
    files = sorted(glob.glob(os.path.join(path, '*.json'))) if os.path.isdir(path) else [path]
    cfgs = [load_config(f) for f in files]
    names = [c.name for c in cfgs]
    if len(set(names)) != len(names): raise SystemExit('Powtórzona nazwa bota w konfiguracjach: ' + ', '.join(names))
    return [Bot(c, out) for c in cfgs if c.enabled]

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--bots', default='bots'); ap.add_argument('--out', default='out')
    ap.add_argument('--once', action='store_true'); ap.add_argument('--loop', type=int, default=0); ap.add_argument('--status', action='store_true')
    a = ap.parse_args(); bots = load_bots(a.bots, a.out)
    if a.status:
        for b in bots: b.status()
        sys.exit(0)
    while True:
        with ThreadPoolExecutor(max(1, len(bots))) as ex: list(ex.map(lambda b: b.step(), bots))
        if not a.loop: break
        time.sleep(a.loop)
