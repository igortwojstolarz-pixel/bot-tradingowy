# Skaner patternów – narzędzia

Strona z wykresem (`docs/index.html`) liczy patterny w przeglądarce i pobiera świece prosto z publicznego API Bitget (zapasowo BingX). Nie potrzebuje serwera ani domeny: włącz GitHub Pages z folderu `/docs` (Settings → Pages → branch `main`, folder `/docs`).

Wykrywanie patternów jest w jednym pliku `docs/patterns.js`, używanym przez stronę i przez backtest.

| Plik | Do czego |
| --- | --- |
| `test.js` | testy detektorów (ręczne świece, brak zaglądania w przyszłość): `node test.js` |
| `backtest.js` | backtest swingowy po opłatach: `node backtest.js plik.csv 4` (CSV: czas_ms,o,h,l,c,vol; 4 = godziny interwału) albo `node backtest.js synthetic` (dane losowe, pokazuje „sufit szczęścia”) |
| `make_mock.js`, `test_page.py` | test strony w Chrome na atrapie danych (Playwright), bez internetu |

Uwaga: narzędzie pokazuje setupy, nie przewagę. Backtesty Węża (3.12.2026) nie wykazały zysku, a na danych losowych najlepsza z kilkuset kombinacji filtrów daje +0,4 do +0,9R czystym przypadkiem, więc wynik na prawdziwych danych trzeba z tym porównać. Tylko paper trading.
