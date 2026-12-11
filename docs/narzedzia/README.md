# Skaner patternów – narzędzia

Strona z wykresem (`docs/index.html`) liczy patterny w przeglądarce i pobiera świece prosto z publicznego API Bitget (zapasowo BingX). Nie potrzebuje serwera ani domeny: włącz GitHub Pages z folderu `/docs` (Settings → Pages → branch `main`, folder `/docs`).

Wykrywanie patternów jest w jednym pliku `docs/patterns.js`, używanym przez stronę i przez backtest.

| Plik | Do czego |
| --- | --- |
| `test.js` | testy detektorów (ręczne świece, brak zaglądania w przyszłość): `node test.js` |
| `fetch_bitget.py` | pobiera historię świec perpa z publicznego API Bitget do CSV: `python3 fetch_bitget.py BTCUSDT 4H 2021-01-01 BTCUSDT_4H.csv` |
| `backtest.js` | backtest swingowy po opłatach: `node backtest.js plik.csv 4` (CSV: czas_ms,o,h,l,c,vol; 4 = godziny interwału; pełna siatka filtrów) albo z dopiskiem `focus` – stałe ustawienia, każdy pattern w czterech filtrach plus baseline bez patternu (rzetelniejsze niż wybór najlepszej kombinacji); `node backtest.js synthetic` to dane losowe i „sufit szczęścia” |
| `grid.js` | szeroka siatka stopów i celów (ATR 0,5–12× i procenty 0,5–12% przy celach 1–30%, w tym SL 9% / TP 21%) × interwały 1m…1D × patterny, osobno kierunek zgodny i odwrócony. Mierzy **nadwyżkę nad rzutem monetą** i porównuje ją z permutacyjnym progiem szumu (maksimum po wszystkich komórkach): `node grid.js BTCUSDT,ETHUSDT,SOLUSDT 1m,5m,15m,30m,1H,4H,12H,1D wyniki.txt` |
| `candidate.js` | sprawdza jednego kandydata z siatki w połowach czasu, latach i na parach: `node candidate.js 1H rejection "SL 1.5ATR/TP 1.5R" odwrotnie BTCUSDT,ETHUSDT` |
| `trend.js`, `trend_check.js` | podążanie za trendem bez patternów (kanał Donchiana 20/55/100/200 świec, trailing 3 ATR, long i short), netto po opłatach; `trend_check.js` rozbija na longi/shorty i liczy obsunięcie |
| `portfolio.js`, `robust.js` | portfel trendowy (Donchian + trailing 3 ATR) na 9 parach: ryzyko 1% na transakcję od stopu, limit ekspozycji, wycena co świecę, opłata 0,12%, funding, porównanie z kup-i-trzymaj; `robust.js` sprawdza gładkość względem N, okres 2019–2020 i samego BTC |
| `events.js` | bateria zdarzeń w obie strony (ruch > 2 ATR, skok wolumenu, RSI, Bollinger, seria 4 świec, wybicie 20) × 6 interwałów × 4 horyzonty, korekta dryfu, próg Bonferroniego, potwierdzenie na innych parach |
| `sekwencje.js`, `pullback.js` | sekwencje 1–3 świec (zielone/czerwone) z filtrami wielkości, wolumenu i trendu w obie strony; cofnięcie w trendzie (long po czerwonych nad EMA, short po zielonych pod EMA) z odjęciem dryfu, t odporne na klastry |
| `calendar.js`, `xsmom.js` | godzina doby, sesje, dzień tygodnia; siła względna między parami (momentum i odwrotnie) |
| `ryzyko.js` | ryzykowna strategia z asymetrią (stały limit straty, zysk bez limitu): rozkład wyników w R na majors / memach / metalach / akcjach, kontrola losowych wejść, symulacja małego konta z bootstrapem i dopłatami, likwidacje wewnątrz świecy |
| `hit20.js`, `metal_split.js` | loteria z wysokim R (wąski stop, cel 10R/20R, dźwignia 50× majors i metale, 10× memy): trafność celu vs losowe wejście po opłacie, 11 warunków sygnałowych, potwierdzenie na innych parach, symulacja konta 200 USD, podział metali na półrocza |
| `gold.js`, `goldtrail.js`, `fetch_spot.py` | złoto dokładniej (4H, PAXG spot od 2022-04 jako nowa próba, perpy PAXG/XAUT/XAU/XAG, kontrola BTC/ETH/SOL): sygnały trendowe (EMA, momentum, wybicie) i losowy kierunek ze stałym stopem i celem, poślizg, long/short osobno, czyszczenie błędnych knotów, symulacja konta 200 USD; `goldtrail.js` = wybicie ze stopem kroczącym ATR, transakcje po kolei, jedna pozycja naraz |
| `newcoins.py`, `fetch_new.py`, `fetch_dead.py`, `probe_delisted.py` | test filtra 90 dni na nowych monetach (Bitget SPOT, dzienne): dzień 0 = start notowań, w dniu 90 kubełki (spadek >=50% / trzymał / wzrost >=10%) i żywy obrót, wejście w dniu 91, wynik po 30/90/180/365 dniach po kosztach vs BTC, podział na ocalałe i wycofane (pary wycofane, których historię Bitget jeszcze oddaje); bez akcji tokenizowanych (`r*`). Wynik: `results_newcoins.txt` |
| `fetch_binance_vision.py` | PRZYGOTOWANE, NIEPRZETESTOWANE: pobieranie dziennych świec spot z data.binance.vision (darmowe pliki Binance, także wycofane pary); wymaga dodania hostów `data.binance.vision` i `s3-ap-northeast-1.amazonaws.com` w ustawieniach |
| `newperp.py`, `fetch_perp_new.py` | test short/long na świeżo otwartych kontraktach USDT-perp Bitget (340 kontraktów krypto od 2023, 154 „nowych” = start razem ze spotem lub przed): dźwignia 5×, cel +100% depozytu (ruch ceny 20%), stop 5% / 10% / likwidacja, wejście po 5 min / 1 h / 4 h / 24 h / 3 / 7 dniach, koszt z poślizgiem, reguły follow/fade, okresy, czułość na poślizg, bootstrap konta 200 USD. Wynik: `results_newperp.txt` |
| `newperp_btc.py` | filtr BTC dla nowych kontraktów perp (rozszerzenie `newperp.py`): stan BTC z zamkniętych świec H4/D1 (ostatnia świeca, EMA20, EMA50, zwrot 7-dniowy) w chwili wejścia; reguła „BTC w górę = long, w dół = short” vs sam short; kontrole: inne wejścia i stopy, okresy, STARE kontrakty, bootstrap po miesiącach, koncentracja w kilku miesiącach. Wynik: `results_newperp_btc.txt` |
| `newperp_exit.py` | warianty wyjścia dla shorta po 24 h na nowych kontraktach perp (rozszerzenie `newperp.py`): stały cel 10–30% ceny, bez celu, trailing 5/10/15%, TP1 20%/50% przy −2/−5/−10% ceny z resztą do celu, na wejście (BE) albo trailing; odsetek kontraktów osiągających dany spadek ceny; konto 200 USD w 10 częściach; tempo listingów i funding dwóch najnowszych. Wynik: `results_newperp_exit.txt` |
| `nlbot/`, `run_bots.py`, `run_replay.py`, `bots/`, `check_bot_vs_backtest.py` | papierowy bot shortów na nowych listingach Bitget (tylko publiczne dane, bez kluczy i zleceń): silnik zgodny z testem co do grosza, wiele botów równolegle z osobnymi stanami i blokadami, logowanie OI i stanu BTC do przodu, tryb replay, szkielet adaptera BingX (nietestowany). Opis: `nlbot/README.md`; wyniki: `results_bot_check.txt`, `results_bot_replay_rules.txt` |
| `bingx_newperp.py` | test shorta po 24 h na nowych kontraktach krypto BingX (335 kontraktów od 2025, świece 1H, funding z API BingX, podział na „nowe” i „stare” wg wcześniejszego wpisu na Bitget i na pół roku). Wynik: `results_bingx_newperp.txt` |
| `funding_test.js`, `fetch_funding.py` | funding jako sygnał kontrariański (Bitget daje tylko ok. 90 dni historii funding) |
| `bias_check.js` | kontrola silnika na danych losowych bez dryfu; pokazuje, że przewaga longów rośnie z wahaniami ceny (wypukłość), nie jest błędem |
| `fetch_all.sh` | pobiera 1m/5m/15m/30m/1H/12H dla jednej pary (API Bitget daje maks. ok. 80 000 świec na interwał, bez świec sekundowych) |
| `results_*.txt` | wyniki z 10.12.2026 (BTC, ETH, SOL; dane Bitget) |

| `make_mock.js`, `test_page.py` | test strony w Chrome na atrapie danych (Playwright), bez internetu |

Uwaga: narzędzie pokazuje setupy, nie przewagę. Backtesty Węża (3.12.2026) nie wykazały zysku, a na danych losowych najlepsza z kilkuset kombinacji filtrów daje +0,4 do +0,9R czystym przypadkiem, więc wynik na prawdziwych danych trzeba z tym porównać. Tylko paper trading.
