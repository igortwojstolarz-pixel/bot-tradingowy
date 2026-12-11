import time, subprocess
from events import build, H
from chd_oi import load as load_oi
from common import prep_events
from chd_fund import run, load
# poczekaj aż skończy się pobieranie OI (wspólny limit 60/min)
while subprocess.run(['pgrep', '-f', 'run_dl2.py'], capture_output=True).stdout.strip(): time.sleep(10)
rows = [e for e in prep_events(build(0.15), load_oi()) if e['dir'] > 0 and e['oi'] >= 0.15]
todo = [(e['sym'], e['t0'] + 3 * H) for e in rows]           # ostatnia godzina świecy zdarzenia: funding na koniec świecy
print('events', len(rows), 'files', len(todo), flush=True)
while True:
    n, left = run(todo)
    print(time.strftime('%H:%M:%S'), 'seria', n, 'zostało', left, flush=True)
    if left == 0 or n == 0: break
