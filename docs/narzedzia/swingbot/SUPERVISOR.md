# Nadzorca swingbota (Claude)

Bot wchodzi i prowadzi pozycję mechanicznie według `configs/*.json`. Nadzorca (Claude) przegląda stan, może dać botowi polecenie i po każdej transakcji zapisuje wnioski. Tylko papier: ani bot, ani nadzorca nie składają prawdziwych zleceń i nie dostają kluczy API.

## Co nadzorca widzi (katalog `out_swingbot/<bot>/`; w GitHub Actions ten sam układ w gałęzi `swingbot-data`, a skrót w `panel.json` i na stronie panelu)
- `state.json`: konto, otwarta pozycja (wejście, stop, cel, MFE/MAE w R), pauza.
- `events.jsonl`: każde zdarzenie (wejście, TP1, przesunięcie stopu, zamknięcie, pominięte, przegapione, polecenia nadzorcy).
- `advice.jsonl`: co 15 minut przy otwartej pozycji: przepływ zleceń (delta zgodna z pozycją w % wolumenu świecy), open interest, funding, MFE/MAE. Tylko doradcze.
- `trades.csv` i `postmortem.csv`: wyniki oraz cechy wejścia i przyczyna wyniku.
- `lessons_auto.md`: automatyczne zestawienia po przyczynach i cechach (z ostrzeżeniem przy małym N).

## Przegląd (kolejność)
1. Czy pozycja jest, czy jest zgodna z zasadami (stop nie szerzej niż na wejściu, jedna pozycja, ryzyko według oceny)?
2. Czy dane doradcze coś pokazują (np. delta przeciw pozycji przez kilka świec z rzędu, spadek OI przy ruchu zgodnym z pozycją)?
3. Czy stało się coś, czego reguły nie przewidują (wiadomość, awaria danych, luka cenowa)?
4. Decyzja: nic nie robię (domyślnie), albo polecenie z listy niżej, z uzasadnieniem zapisanym w polu `reason`.

## Polecenia
Na GitHubie: plik `commands/<bot>.json` w gałęzi `feat/skaner-patternow` (katalog `docs/narzedzia/swingbot/commands/`). `gh_run.sh` kopiuje go przed każdym krokiem (co 1–2 minuty) do katalogu bota jako `overrides.json`, więc polecenie dochodzi do bota po kilkudziesięciu sekundach od wypchnięcia (`git push` na tę gałąź). Gałąź danych `swingbot-data` jest nadpisywana przez bota i nie służy do poleceń. Lokalnie: `out_swingbot/<bot>/overrides.json`. Każde polecenie ma `id` i `ts` (ms).
```json
{"actions": [
  {"id": "2026-12-12-01", "ts": 1765490000000, "type": "veto_entry", "until_ts": 1765500000000, "reason": "..."},
  {"id": "2026-12-12-02", "ts": 1765490000000, "type": "pause",      "until_ts": 1765500000000, "reason": "..."},
  {"id": "2026-12-12-03", "ts": 1765490000000, "type": "close_now",  "reason": "..."},
  {"id": "2026-12-12-04", "ts": 1765490000000, "type": "set_stop",   "price": 88000.0, "reason": "..."}
]}
```
- Każde polecenie wykonuje się raz (po `id`) i trafia do `events.jsonl`. `close_now` i `set_stop` ze `ts` starszym niż 30 minut są pomijane (zabezpieczenie przed odtworzeniem starych poleceń na nowej pozycji).
- `set_stop` przesuwa stop tylko w stronę zysku i tylko za cenę rynkową, nigdy szerzej (zasada z procedury Węża pkt 7 i 8). Odrzucone polecenie też jest w dzienniku.
- `close_now` zamyka po cenie zamknięcia ostatniej zamkniętej świecy, którą bot prowadzi pozycję (M1 przy `manage_tf: 1m`, inaczej M15); przed poleceniem bot dogania świece, więc stop lub cel, które padły wcześniej, mają pierwszeństwo.
- Dokładanie do pozycji, przesuwanie stopu w złą stronę i zmiana zasad wejścia nie są poleceniami. Zasady zmienia się w konfiguracji i opisuje w dokumencie.

## Bot `btc_touch_e`: góra-dół od strefy do strefy (epoka 3, decyzja użytkownika 17.12.2026)
Od epoki 3 bot e gra „góra-dół” i **nadzorca w nim nie ingeruje**: zatrzymuje go tylko stop (decyzja użytkownika 17.12.2026: „tylko SL go zatrzymuje”). Polecenia `close_now`, `set_stop`, `pause` i `veto_entry` dla e są w epoce 3 wyłączone z użycia; nadzorca tylko obserwuje, opisuje i zapisuje wnioski. Dotychczasowa zasada „własny osąd nadzorcy” (CHoCH H1, zamknięcie za strefą itd.) dotyczy tylko pozycji z epoki 2, dopóki jest otwarta.
- **Wejście:** pierwsze dotknięcie ważnej strefy H1/H4 (long z popytu, short z podaży), bez CHoCH, bez potwierdzenia, bez filtra trendu. Wejście na otwarciu następnej świecy M15.
- **Cel:** krawędź najbliższej przeciwnej strefy z chwili wejścia, **bez minimalnego celu** (`min_room_r` 0; wejście pomijane tylko, gdy przeciwna strefa jest dalej niż 10R). Ustalony przy wejściu.
- **Odwrócenie:** gdy cena dojdzie do celu, pozycja zamyka się na krawędzi strefy, a dotknięcie tej strefy otwiera pozycję w drugą stronę (też gdy strefa była dotykana wcześniej; w każdym innym wypadku sygnałem jest tylko PIERWSZE dotknięcie strefy). Wejście w drugą stronę następuje na otwarciu kolejnej świecy M15 (do 15 minut po celu), z własnym stopem i własnym celem.
- **Odwrócenie na każdej przeciwnej strefie (`dyn_flip`, decyzja użytkownika 31.12.2026):** otwarta pozycja zamyka się i odwraca także na przeciwnej strefie, która powstała po wejściu (np. long, gdy cena wchodzi w nową strefę podaży H1/H4). Sygnałem jest dotknięcie przeciwnej strefy po wejściu, czyli ten sam sygnał, który bez pozycji otworzyłby pozycję w drugą stronę. Wyjście po cenie otwarcia świecy M15 następującej po dotknięciu (ta sama cena i chwila co wejście w drugą stronę, do 15 minut po dotknięciu, nie po krawędzi strefy). Cel z wejścia zostaje jako dalszy limit. Odwrócenie przechodzi zwykłe filtry wejścia (stop, `rmin`/`rmax`, cel w przeciwnej strefie); gdy nie przejdzie, bot stoi z boku do nowego dotknięcia. Sygnał starszy niż 10 minut jest pomijany (`pominięte_zamknięcie`), więc reguła działa od nowych dotknięć, nie wstecz. Zdarzenia: `dyn_flip_start`, `strefa` (zamknięcie), potem `zamknięta` z rodzajem `strefa`. Zasada „nadzorca nie ingeruje” zostaje.
  - **Hipoteza zapisana przed testem (31.12.2026):** (1) zamykanie i odwracanie na każdej przeciwnej strefie daje wyższy średni wynik netto w R niż cel ustalony przy wejściu; (2) w silnym trendzie reguła ucina zysk i daje serie drobnych odwróceń (koszt ok. 0,12–0,15R na transakcję), co może ją pogorszyć. Test: dodać do `replay.py` wariant F10 z `dyn_flip` i porównać z F10 na 751 dotknięciach, osobno obie połowy roku; brać pod uwagę tylko, jeśli znak różnicy jest ten sam w obu połowach.
  - **Opis, nie wniosek:** symulacja na danych z `swingbot-data` (28.12 08:15 – 31.12 08:15, ta sama pozycja long): z `dyn_flip` 9 transakcji, suma +0,30R netto, 2 stopy shortów w rosnącym rynku, konto 1010,7 USDT i otwarty short; bez `dyn_flip` long jedzie z MFE 4,54R (ok. +4,0R na papierze). N = 1 odcinek rynku.
- **Stop:** za dalszym brzegiem strefy albo skrajnością świecy dotykającej, **+1,0%** (`buf` 0,01). Po stopie bot stoi z boku i czeka na NOWE dotknięcie strefy (sygnał sprzed zamknięcia pozycji się nie liczy). Stop się nie przesuwa, limit czasu 240 h.
- **Wielkość:** depozyt 25% konta, dźwignia stała 10x, czyli pozycja 2,5x konta; ryzyko w USDT wynika z odległości stopu (przy stopie 2% strata ok. 5% konta). Limit stopu 5% (`rmax`) gwarantuje likwidację min. 2x dalej niż stop.
- **Konto:** 1000 USDT, epoka 3. Otwarta pozycja z epoki 2 jest prowadzona do końca starymi zasadami (stop 0,1%, cel 4R), potem następuje reset konta, a pliki epoki 2 zostają jako `*_epoka2.*`.
- **Hipoteza zapisana przed testem (17.12.2026):** (1) szerszy bufor stopu (0,5–1,0% zamiast 0,1%) poprawia wynik netto w R wejść na dotknięciu; (2) tryb góra-dół z celem w przeciwnej strefie nie jest gorszy niż stały cel 4R. Test: `replay.py`, warianty B01–B15 (cel 4R, bufor 0,1/0,5/1,0/1,5%) i F01–F15 (góra-dół) na 751 dotknięciach, osobno obie połowy roku; główne porównanie F10 (konfiguracja e) z B01; brać pod uwagę tylko, jeśli lepiej w obu połowach. Brakujące do pełnego testu: roczne dane badawcze (`h1.json`, `m15.json`, `fp_btc.pkl`).
- **Pierwszy opis (nie wniosek):** na 62 dniach danych z `swingbot-data` (N 37–57) wszystkie warianty góra-dół wychodzą na minusie (F10: N 44, trafione cele 30%, brutto −0,30R, netto −0,41R, t −2,0; obie połowy ujemne; stały cel 4R z buforem 0,1%: netto −0,46R). N < 20 w grupach, brak wniosku o skuteczności.
- Pliki z poprzednich epok leżą w `btc_touch_e/*_epoka1.*` (konto 1477,81 USDT po dwóch transakcjach) i `*_epoka2.*` (po resecie z 15.12.2026).

## Bot `btc_odbicia`: pomiar siły odbić (bez nadzorcy)
Osobny bot (od 15.12.2026; wcześniej tryb bota e) liczy KAŻDE dotknięcie ważnej strefy H1/H4 (pierwsze, drugie, piąte) jako osobną papierową transakcję: wiele naraz, w obie strony, bez filtra trendu, trzy cele po 1/3 pozycji (1R, 2R, 3R), stop się nie rusza, limit 240 h. Konto papierowe: start 1000 USDT, ryzyko 0,5% konta na dotknięcie, księgowane są dotknięcia na żywo od 14.12.2026 20:18 UTC. Wyniki w `btc_odbicia/odbicia.csv` i w tabeli „Siła odbić” na panelu.
- Nadzorca nie ingeruje: bot nie ma pozycji w `state.json`, polecenia go nie dotyczą. Pomiar ma być czysty i niezależny od bota e.
- Po pojedynczych dotknięciach nie dopisuje się wierszy do `lessons/` ani rad. W niedzielnym przeglądzie dodaje się do `lessons/rady.md` krótkie zestawienie z `btc_odbicia/odbicia.csv` według numeru dotknięcia (N, odsetek 1R/2R/3R, średnie R netto, osobno wiersze `na_zywo`), w porównaniu z czystym przypadkiem (ok. 50% / 33% / 25%).

## Zasady uczenia się
- Wniosek z `lessons_auto.md` ma wagę dopiero od 20 transakcji w grupie. Wcześniej to tylko opis.
- Nie zmieniam zasad po jednej, dwóch stratach. Zmiana wymaga: hipotezy zapisanej przed sprawdzeniem, testu na całej historii (z podziałem na połowy) i zapisu w dokumencie projektu.
- Dane doradcze (przepływ zleceń, OI, mapa likwidacji) nie zamykają pozycji automatycznie, dopóki reguła oparta na nich nie przejdzie testu na historii. Do tego czasu zbieramy je w `advice.jsonl` i sprawdzamy po fakcie, czy ostrzeżenie miało rację.
- Miejsce na mapę likwidacji: dopisujemy `advisors: ["liqmap"]` i adapter w `runner._advise` zasilany plikiem lub API dostawcy. Bez zakupu nic nie jest potrzebne.

## Tryb nauczyciela
Poza decyzjami nadzorca uczy użytkownika: tłumaczy, co się stało i dlaczego, i podpowiada, co można zmienić. Zasady:
- Po każdej zamkniętej transakcji i raz w tygodniu (niedziela) dopisuje wpis do `lessons/rady.md` (gałąź `feat/skaner-patternow`, katalog `docs/narzedzia/swingbot/lessons/`): data; co się stało (wejście, przebieg, wyjście, wynik w R, prostym językiem); czego to uczy (z danych: post mortem, MFE/MAE, dane doradcze); co można zmienić (jedna hipoteza z uzasadnieniem i sposobem sprawdzenia na historii: 560 wyzwoleń, podział na połowy roku); pewność (N, ostrzeżenie przy N < 20).
- Rada to hipoteza do testu, nie zmiana zasad. Zasad nie zmieniamy po jednej czy dwóch transakcjach; zmiana wymaga testu na historii i zapisu w dokumencie projektu, a o jej wprowadzeniu decyduje użytkownik.
- Porównania wariantów robimy na tych samych wejściach (a, b, b2, c, d mają wspólne wyzwolenia, d pomija część z braku strefy docelowej), na wynikach w R, nie w USDT. Przy ok. 6 wejściach na miesiąc różnice między wariantami będą widoczne dopiero po kilku miesiącach.
- Na pytanie użytkownika w rozmowie („rady”, „co zmienić”) Claude czyta `lessons/rady.md`, dane botów i odpowiada krótko, z liczbą transakcji obok każdej rady.

## Po każdej zamkniętej transakcji
Do `lessons.md` w katalogu bota: data, wynik R, przyczyna (z postmortem), czy wejście spełniało wszystkie warunki, co mówiły dane doradcze, jedno zdanie wniosku oznaczone „hipoteza” albo „zasada potwierdzona”.
