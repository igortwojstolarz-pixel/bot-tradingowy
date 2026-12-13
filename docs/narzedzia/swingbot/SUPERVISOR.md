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

## Bot `btc_touch_e`: pozycję prowadzi nadzorca z własnego osądu
Bot e wchodzi automatycznie na pierwszym dotknięciu ważnej strefy, w obie strony i bez filtra trendu H4 (gra od strefy do strefy), ze stopem początkowym za dalszym brzegiem strefy i mechanicznym zapasem na wypadek braku nadzorcy: cel w krawędzi najbliższej przeciwnej strefy (wejście tylko przy co najmniej 2R do niej), trzymanie najwyżej 240 godzin. W historii takie wejście samo w sobie jest wyraźnie na minusie (brutto ok. −0,3R, netto ok. −0,6R, trafienie ok. 15%), więc wynik zależy od decyzji nadzorcy, a nie od reguł bota. Dlatego dla tego bota, i tylko dla niego, uzasadnienie polecenia może opierać się na ocenie nadzorcy, jeśli jest konkretne i sprawdzalne.
- Co wolno: te same cztery polecenia co zawsze (`veto_entry`, `pause`, `close_now`, `set_stop` tylko w stronę zysku i nigdy szerzej). Nie wolno dokładać do pozycji, odwracać jej ani zmieniać celu, stopu początkowego i konfiguracji.
- Na czym wolno oprzeć decyzję: struktura H1/H4 po wejściu (zamknięta świeca H1 z CHoCH przeciw pozycji, zamknięcie H1 za strefą wejścia, nieudane wybicie, dojście do przeciwnej strefy lub poziomu D1 i odrzucenie), dane doradcze (delta przeciw pozycji przez kilka kwadransów, spadek OI przy ruchu zgodnym z pozycją, funding), oraz powody z procedury (awaria danych, naruszenie zasad). Pojedyncza świeca M15 albo przeczucie to za mało.
- Zapis: w `reason` konkretne świece (czas UTC, poziomy), wartości danych doradczych i alternatywa, którą się odrzuca. Najwyżej jedna decyzja na 15 minut, bez zmiany zdania w kolejnym przeglądzie, jeśli nic nowego nie doszło.
- Uczenie się: po zamknięciu transakcji z udziałem nadzorcy dopisz do `lessons/btc_touch_e.md`, co by było bez interwencji (czy cena doszła do stopu początkowego albo do strefy docelowej w kolejnych świecach H1, do 48 godzin), ile R dała decyzja względem tego scenariusza i co z tego wynika jako hipoteza. Wnioski o skuteczności nadzorcy mają wagę dopiero od 20 transakcji; wcześniej to opis.
- Bot e prowadzi własną pozycję, więc zasada „to samo polecenie dla wszystkich botów z tą samą pozycją” go nie dotyczy; boty a, b, b2, c i d nadal są prowadzone według starych zasad.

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
