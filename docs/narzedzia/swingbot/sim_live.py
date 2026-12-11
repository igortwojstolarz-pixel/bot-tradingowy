"""Test całego toru (dane z API, silnik, stan, dziennik, post mortem) na wskazanym fragmencie przeszłości: krokami po 15 minut od --start do --end.
Dane świec i transakcji idą z publicznego API Bitget (świece) i z plików historycznych (absorpcja starszych godzin). Nie zmienia nic poza katalogiem --out.
  python3 swingbot/sim_live.py --start 2026-01-23T12:00 --end 2026-01-26T00:00 --out /tmp/sim --zone-days 14"""
import sys, os, glob, argparse, datetime as dt, shutil
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from nlbot.exchanges import get_exchange, RateLimiter
from swingbot.runner import load_config, Bot, Hub
def ms(s): return int(dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--start'); ap.add_argument('--end'); ap.add_argument('--out'); ap.add_argument('--zone-days', type=int, default=14)
    ap.add_argument('--configs', default='swingbot/configs'); ap.add_argument('--step-min', type=int, default=15); ap.add_argument('--fresh', action='store_true'); ap.add_argument('--manage-tf', default='m15', help="prowadzenie pozycji: m15 (domyślnie w teście) albo 1m (świece minutowe z API, tylko gdy API zwraca M1 z tego okresu)")
    a = ap.parse_args()
    if a.fresh: shutil.rmtree(a.out, ignore_errors=True)
    cfgs = [load_config(f) for f in sorted(glob.glob(os.path.join(a.configs, '*.json')))]
    for c in cfgs: c.update(zone_life_days=a.zone_days, advisors=[], max_entry_lag_min=20, abs_budget_s=3600, manage_tf=a.manage_tf)
    ex = get_exchange('bitget'); ex.lim = RateLimiter(8); hub = Hub(ex, os.path.join(a.out, '_shared'), a.zone_days, True, 0); bots = [Bot(c, a.out, hub) for c in cfgs]
    now = ms(a.start); end = ms(a.end)
    while now <= end:
        for b in bots: b.step(now + 60000)       # minuta po otwarciu świecy: świeca poprzednia jest zamknięta
        now += a.step_min * 60000
    for b in bots: b.status()
