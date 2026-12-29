"""Pobiera i przygotowuje dane do backtestu w mt5/test/dane/ (ok. 60 MB, poza repo).
  2015-04..2020-11  XAUUSD M15  github.com/TheSnowGuru/Financial-Time-Series-Data-Features (MIT)
  2020-11..2023-09  XAUUSD M5   jw.
  2023-09..2025-12  PAXGUSDT M5 (token złota, spot Binance), 2026-01..2026-11 XAUUSDT M5 (perp Binance)
PAXG nie ma przerw w handlu i ma płytki rynek, więc godziny zamknięcia rynku złota są wycięte,
a pojedyncze knoty powyżej 0,7% niepotwierdzone przez sąsiednie świece przycięte."""
import csv, datetime as dt, io, os, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dane')
GH = 'https://raw.githubusercontent.com/TheSnowGuru/Financial-Time-Series-Data-Features/main/commodities/gold/'
S3 = 'https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/'
U = dt.timezone.utc

def get(url):
    return urllib.request.urlopen(url, timeout=120).read()

def spot(name, out, lo, hi):
    n = 0
    with open(os.path.join(OUT, out), 'w') as f:
        for line in get(GH + name).decode().splitlines()[1:]:
            p = line.split('\t')
            if len(p) >= 5 and lo <= p[0] < hi:
                t = dt.datetime.strptime(p[0], '%Y-%m-%d %H:%M:%S').replace(tzinfo=U).timestamp()
                f.write('%d,%s,%s,%s,%s\n' % (t, *p[1:5])); n += 1
    print(out, n)

def month(ym):
    y, m = ym
    kind, sym = ('spot', 'PAXGUSDT') if y < 2026 else ('futures/um', 'XAUUSDT')
    z = zipfile.ZipFile(io.BytesIO(get(f'{S3}{kind}/monthly/klines/{sym}/5m/{sym}-5m-{y}-{m:02d}.zip')))
    rows = [r for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))) if r and r[0].isdigit()]
    return [[int(r[0]) // (10**6 if int(r[0]) > 10**14 else 1000), *map(float, r[1:5])] for r in rows]

def is_open(t):
    d = dt.datetime.fromtimestamp(t, U); w, h = d.weekday(), d.hour
    return not (w == 5 or (w == 4 and h >= 21) or (w == 6 and h < 23) or h == 22)

def binance(out):
    months = [(y, m) for y in range(2023, 2027) for m in range(1, 13) if (2023, 9) <= (y, m) <= (2026, 11)]
    with ThreadPoolExecutor(6) as p:
        rows = {r[0]: r for part in p.map(month, months) for r in part}
    lo = dt.datetime(2023, 9, 12, tzinfo=U).timestamp()
    r = [rows[t] for t in sorted(rows) if t >= lo and is_open(t)]
    for i, x in enumerate(r):
        a, b = r[max(i - 1, 0)], r[min(i + 1, len(r) - 1)]
        hi, low = max(x[1], x[4], a[4], b[1], b[4]), min(x[1], x[4], a[4], b[1], b[4])
        if x[2] > hi * 1.007: x[2] = hi * 1.001
        if x[3] < low * 0.993: x[3] = low * 0.999
    with open(os.path.join(OUT, out), 'w') as f:
        f.writelines('%d,%.2f,%.2f,%.2f,%.2f\n' % tuple(x) for x in r)
    print(out, len(r))

os.makedirs(OUT, exist_ok=True)
with ThreadPoolExecutor(4) as p:
    for j in [p.submit(spot, 'XAUUSD_H4.csv', 'rozgrzewka_h4.csv', '2011', '2024'),
              p.submit(spot, 'XAUUSD_M15.csv', '2015-2020_m15.csv', '2015-04-01', '2020-11-14'),
              p.submit(spot, 'XAUUSD_M5.csv', '2020-2023_m5.csv', '2020-11-14', '2023-09-12'),
              p.submit(binance, '2023-2026_m5.csv')]: j.result()
