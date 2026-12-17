# Wnioski nadzorcy: btc_touch_e

Transakcje starego trybu bota e (jedno wejście na pierwszym dotknięciu, z kontem), który 14.12 nadal działa z gałęzi main.

| data wyjścia (UTC) | wynik R netto | wyjście i przyczyna | czy wejście spełniało warunki | dane doradcze | wniosek |
|---|---|---|---|---|---|
| 2026-12-14 11:43 (long od 14.12 09:15) | −1,35R (brutto −1,00R) | stop 46 737,6; post mortem: brak_kontynuacji, MFE 0,36R, MAE 1,42R | Według reguł bota e tak: pierwsze dotknięcie strefy H1 46 840–47 027 (absorpcja 1032 BTC), miejsce do celu 5,9R, ocena B, ryzyko 150 USDT, 80×. Według Węża v2.0 nie: przeciw trendowi H4, bez CHoCH i potwierdzenia, zaraz po spadkowej świecy H1 08:00 (wolumen 2,26× MA20), stop tylko 0,1% pod knotem. | Delta przeciw pozycji w pierwszych 3 świecach M15 (−25,5 / −11,5 / −10,2%), potem głównie zgodna; OI 37 367 → 37 524; funding ok. +0,01% (przeciw long). Wyraźnego ostrzeżenia przed stopem nie było. | Hipoteza: stop 0,1% pod knotem świecy dotykającej jest za ciasny (koszt 0,35R, wybicie knotem). |
| 2026-12-14 22:34 (short od 14.12 16:15) | +5,68R (brutto +6,11R) | cel 45 910,7 (przeciwna strefa), bez interwencji; post mortem: cel, MFE 7,95R, MAE 0,60R | Według reguł bota e tak: pierwsze dotknięcie świeżej strefy oporu H1 46 976–47 278 (knot świecy 15:00, wolumen 2,28× MA20), miejsce do celu 6,1R, ocena B, ryzyko 119,65 USDT, 100×. Według Węża v2.0 częściowo: zgodnie z trendem H4, ale bez CHoCH M15 i potwierdzenia, stop tylko 0,1% nad knotem. | Delta przeciw pozycji w 13 z 26 świec M15, najdłużej 4 z rzędu (18:00–18:45; fałszywy alarm, potem nowy dołek); OI 36 991 → 36 101; funding lekko dodatni (za shortem). | Hipoteza: dotknięcia zgodne z trendem H4 dają lepszy wynik niż dotknięcia przeciw trendowi. |

## Epoka 2 (od 15.12.2026, konto 1000 USDT)

| data wyjścia (UTC) | wynik R netto | wyjście i przyczyna | czy wejście spełniało warunki | dane doradcze | wniosek |
|---|---|---|---|---|---|
| 2026-12-16 15:26 (long od 16.12 15:15) | −1,39R (brutto −1,09R) | stop 43 057, wykonany po 43 035,8 po 11 minutach, bez interwencji; post mortem: szybki_stop_brak_kontynuacji, MFE 0,03R, MAE 1,60R | Według reguł bota e tak: pierwsze dotknięcie strefy H1 ok. 43 233–43 425 (dolny knot świecy 14:00, wolumen 2,51× MA20, absorpcja 1868 BTC), miejsce do przeciwnej strefy 7,9R, ocena B, ryzyko 150 USDT, 70×. Według Węża v2.0 nie: przeciw trendowi H4, bez CHoCH, strefa miała 0 h, stop 0,59% z buforem tylko 0,1% pod knotem. | Tylko odczyt przy wejściu: delta −6% (przeciw long), OI 37 944, funding +0,006% (przeciw long). | Hipoteza: dotknięcie w pierwszej godzinie życia strefy, w trakcie spadku, daje gorszy wynik niż dotknięcie strefy starszej. |
