#!/usr/bin/env python3
"""Uruchamia jednego lub wiele swingbotów naraz (tylko papier, publiczne dane Bitget, bez kluczy).
  python3 run_swingbot.py --configs swingbot/configs --out out_swingbot --once       # jeden przebieg wszystkich włączonych botów
  python3 run_swingbot.py --configs swingbot/configs --out out_swingbot --loop 300   # co 5 minut
  python3 run_swingbot.py --configs swingbot/configs --out out_swingbot --status"""
import sys, os, glob, time, argparse
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nlbot.exchanges import get_exchange, RateLimiter
from swingbot.runner import load_config, Bot, Hub
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--configs', default='swingbot/configs'); ap.add_argument('--out', default='out_swingbot')
    ap.add_argument('--once', action='store_true'); ap.add_argument('--loop', type=int, default=0); ap.add_argument('--status', action='store_true')
    a = ap.parse_args(); files = sorted(glob.glob(os.path.join(a.configs, '*.json'))) if os.path.isdir(a.configs) else [a.configs]
    cfgs = [load_config(f) for f in files]; names = [c['name'] for c in cfgs]
    if len(set(names)) != len(names): raise SystemExit('Powtórzona nazwa bota: ' + ', '.join(names))
    cfgs = [c for c in cfgs if c['enabled']]; ex = get_exchange('bitget'); ex.lim = RateLimiter(8)
    zl = max(c['zone_life_days'] for c in cfgs); hub = Hub(ex, os.path.join(a.out, '_shared'), zl, any(c['use_hft'] for c in cfgs))
    bots = [Bot(c, a.out, hub) for c in cfgs]
    if a.status:
        for b in bots: b.status()
        print(f"dane wspólne: świece H1 {len(hub.h1)}, M15 {len(hub.m15)}, pamięć absorpcji {len(hub.ab)} świec"); sys.exit(0)
    while True:
        with ThreadPoolExecutor(max(1, len(bots))) as p: list(p.map(lambda b: b.step(), bots))
        if not a.loop: break
        time.sleep(a.loop)
