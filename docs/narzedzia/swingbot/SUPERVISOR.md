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

## Bot `btc_touch_e`: zwykła pozycja z wejściem na dotknięciu, nadzór z własnego osądu
Od 15.12.2026 (epoka 2, konto 1000 USDT) bot e działa jak a/b/b2/c/d: jedna pozycja w `state.json`, stały cel 4R, prowadzenie po M1. Różni się wejściem i filtrem: pierwsze dotknięcie ważnej strefy (long z popytu, short z podaży), bez CHoCH, bez potwierdzenia i bez filtra trendu EMA50 H4 (decyzja użytkownika 15.12.2026). W historii samo takie wejście jest na minusie (cel 4R bez trendu: brutto −0,13R, netto −0,41R, N 257; z trendem netto −0,21R, N 156), więc wynik zależy od tego, czy nadzorca coś dodaje. Dlatego dla tego bota, i tylko dla niego, uzasadnienie polecenia może opierać się na konkretnej ocenie struktury po wejściu (decyzja użytkownika 13–15.12.2026).
- Co wolno: te same cztery polecenia co zawsze (`veto_entry`, `pause`, `close_now`, `set_stop` tylko w stronę zysku i nigdy szerzej). Nie wolno dokładać do pozycji, odwracać jej ani zmieniać celu, stopu początkowego i konfiguracji.
- Na czym wolno oprzeć decyzję: zamknięta świeca H1 z CHoCH przeciw pozycji, zamknięcie H1 za strefą wejścia (strefa unieważniona), nieudane wybicie, dojście do przeciwnej strefy lub poziomu D1 i odrzucenie, dane doradcze przeciw pozycji przez kilka kwadransów (potwierdzone strukturą), awaria danych albo naruszenie zasad. Pojedyncza świeca M15 i przeczucie to za mało.
- Zapis: w `reason` konkretne świece (czas UTC), poziomy, wartości danych i odrzucona alternatywa. Najwyżej jedna decyzja na przegląd, bez zmiany zdania, jeśli nic nowego nie doszło.
- Uczenie się: po zamknięciu transakcji wiersz w `lessons/btc_touch_e.md`, a przy transakcji zamkniętej lub zmienionej przez nadzorcę także, co by było bez interwencji (czy cena doszła do stopu początkowego albo celu 4R w kolejnych świecach H1, do 48 godzin), ile R dała decyzja względem tego scenariusza i hipoteza. Wnioski o skuteczności nadzorcy mają wagę od 20 transakcji; wcześniej to opis.
- Polecenia dla e są indywidualne: jego pozycja zwykle różni się od pozostałych, więc zasada „to samo polecenie dla wszystkich botów z tą samą pozycją” go nie dotyczy (boty a, b, b2, c i d prowadzone są dalej wg starych zasad).
- Pliki z poprzedniej epoki (stare wejścia e, cel w przeciwnej strefie, konto 1477,81 USDT po dwóch transakcjach) leżą w `btc_touch_e/*_epoka1.*` i są tylko do wglądu.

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
