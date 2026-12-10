"""PRZYGOTOWANE, NIEPRZETESTOWANE: pobieranie dziennych świec SPOT z data.binance.vision (darmowe, oficjalne pliki Binance).
Działa dopiero po dodaniu hostów w claude.ai: Ustawienia -> Możliwości -> dozwolone domeny:
    data.binance.vision   oraz   s3-ap-northeast-1.amazonaws.com   (lista symboli, także wycofanych)
Użycie: python3 fetch_binance_vision.py USDT 2021-01 data/binance   (kwota, od miesiąca, folder)
Wynik: data/binance/SYMBOL.csv w tym samym formacie co data/new (t,o,h,l,c,v,q), t w ms.
Uwaga: od 2025 pliki spot mają znaczniki czasu w mikrosekundach - skrypt to wykrywa."""
import sys, io, zipfile, re, time, urllib.request, urllib.parse, os
from concurrent.futures import ThreadPoolExecutor
quote = sys.argv[1] if len(sys.argv) > 1 else 'USDT'
since = sys.argv[2] if len(sys.argv) > 2 else '2021-01'
out = sys.argv[3] if len(sys.argv) > 3 else 'data/binance'
os.makedirs(out, exist_ok=True)
S3 = 'https://s3-ap-northeast-1.amazonaws.com/data.binance.vision'
BASE = 'https://data.binance.vision/data/spot/monthly/klines'

def get(url, tries=4):
    for a in range(tries):
        try: return urllib.request.urlopen(url, timeout=40).read()
        except Exception: time.sleep(0.8 * (a + 1))
    return None

def list_prefixes(prefix):
    res, marker = [], ''
    while True:
        u = f'{S3}?delimiter=/&prefix={urllib.parse.quote(prefix)}' + (f'&marker={urllib.parse.quote(marker)}' if marker else '')
        x = get(u)
        if not x: break
        t = x.decode()
        res += re.findall(r'<Prefix>([^<]+)</Prefix>', t)[1:]
        if '<IsTruncated>true</IsTruncated>' in t:
            m = re.findall(r'<NextMarker>([^<]+)</NextMarker>', t); marker = m[0] if m else res[-1]
        else: break
    return res

def one(sym):
    rows = {}
    # pliki są miesięczne: próbujemy kolejne miesiące od 'since' do dziś (brakujący miesiąc = brak pliku)
    y, m = map(int, since.split('-')); ty, tm = time.gmtime().tm_year, time.gmtime().tm_mon
    while (y, m) <= (ty, tm):
        z = get(f'{BASE}/{sym}/1d/{sym}-1d-{y}-{m:02d}.zip', tries=2)
        if z:
            with zipfile.ZipFile(io.BytesIO(z)) as zf:
                for line in zf.read(zf.namelist()[0]).decode().splitlines():
                    p = line.split(',')
                    if not p[0].isdigit(): continue
                    t = int(p[0]); t = t // 1000 if t > 10**14 else t
                    rows[t] = (t, p[1], p[2], p[3], p[4], p[5], p[7])
        m += 1
        if m > 12: y, m = y + 1, 1
    if rows:
        with open(f'{out}/{sym}.csv', 'w') as f:
            f.write('t,o,h,l,c,v,q\n')
            for t in sorted(rows): f.write(','.join(map(str, rows[t])) + '\n')
    return sym, len(rows)

syms = [p.rstrip('/').split('/')[-1] for p in list_prefixes('data/spot/monthly/klines/')]
syms = [s for s in syms if s.endswith(quote)]
print(len(syms), 'symboli', quote, '(razem z wycofanymi)')
with ThreadPoolExecutor(6) as ex:
    res = list(ex.map(one, syms))
print(sum(1 for _, n in res if n), 'z danymi')
