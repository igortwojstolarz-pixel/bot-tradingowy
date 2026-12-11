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

## Polecenia (`out_swingbot/<bot>/overrides.json`; na GitHubie plik w gałęzi `swingbot-data`, którą bot nadpisuje co kilka minut, więc polecenie trzeba dopisać i wypchnąć między jego przebiegami albo przez dodatkowy mechanizm; do ustalenia z użytkownikiem)
```json
{"actions": [
  {"id": "2026-12-12-01", "type": "veto_entry", "until_ts": 1765500000000, "reason": "..."},
  {"id": "2026-12-12-02", "type": "pause",      "until_ts": 1765500000000, "reason": "..."},
  {"id": "2026-12-12-03", "type": "close_now",  "reason": "..."},
  {"id": "2026-12-12-04", "type": "set_stop",   "price": 88000.0, "reason": "..."}
]}
```
- Każde polecenie wykonuje się raz (po `id`) i trafia do `events.jsonl`.
- `set_stop` przesuwa stop tylko w stronę zysku i tylko za cenę rynkową, nigdy szerzej (zasada z procedury Węża pkt 7 i 8). Odrzucone polecenie też jest w dzienniku.
- `close_now` zamyka po cenie ostatniej zamkniętej świecy M15.
- Dokładanie do pozycji, przesuwanie stopu w złą stronę i zmiana zasad wejścia nie są poleceniami. Zasady zmienia się w konfiguracji i opisuje w dokumencie.

## Zasady uczenia się
- Wniosek z `lessons_auto.md` ma wagę dopiero od 20 transakcji w grupie. Wcześniej to tylko opis.
- Nie zmieniam zasad po jednej, dwóch stratach. Zmiana wymaga: hipotezy zapisanej przed sprawdzeniem, testu na całej historii (z podziałem na połowy) i zapisu w dokumencie projektu.
- Dane doradcze (przepływ zleceń, OI, mapa likwidacji) nie zamykają pozycji automatycznie, dopóki reguła oparta na nich nie przejdzie testu na historii. Do tego czasu zbieramy je w `advice.jsonl` i sprawdzamy po fakcie, czy ostrzeżenie miało rację.
- Miejsce na mapę likwidacji: dopisujemy `advisors: ["liqmap"]` i adapter w `runner._advise` zasilany plikiem lub API dostawcy. Bez zakupu nic nie jest potrzebne.

## Po każdej zamkniętej transakcji
Do `lessons.md` w katalogu bota: data, wynik R, przyczyna (z postmortem), czy wejście spełniało wszystkie warunki, co mówiły dane doradcze, jedno zdanie wniosku oznaczone „hipoteza” albo „zasada potwierdzona”.
