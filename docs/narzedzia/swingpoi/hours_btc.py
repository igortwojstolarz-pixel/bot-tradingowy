"""Lista godzin BTC do pobrania z CryptoHFTData (trades): godziny świec źródłowych RV>=2 na H1 i H4, tylko okresy z danymi (od 27.12.2025). Zapis: hours.json"""
import json, datetime as dt
from zones import *
rows = json.load(open('h1.json'))['BTCUSDT']; s1 = arrays(rows); s4 = resample(s1, 4); r1 = rv(s1); r4 = rv(s4)
ok = lambda t: dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).date() >= dt.date(2025, 12, 27)
hrs = {int(s1['t'][i]) for i in range(len(s1['t'])) if r1[i] >= 2 and ok(s1['t'][i])}
for j in range(len(s4['t'])):
    if r4[j] >= 2 and ok(s4['t'][j]): hrs |= {int(s4['t'][j]) + k * H for k in range(4)}
json.dump(sorted(hrs), open('hours.json', 'w')); print(len(hrs), 'godzin')
