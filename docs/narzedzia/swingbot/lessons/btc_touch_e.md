# Wnioski nadzorcy: btc_touch_e

Transakcje starego trybu bota e (jedno wejście na pierwszym dotknięciu, z kontem), który 14.12 nadal działa z gałęzi main.

| data wyjścia (UTC) | wynik R netto | wyjście i przyczyna | czy wejście spełniało warunki | dane doradcze | wniosek |
|---|---|---|---|---|---|
| 2026-12-14 11:43 (long od 14.12 09:15) | −1,35R (brutto −1,00R) | stop 46 737,6; post mortem: brak_kontynuacji, MFE 0,36R, MAE 1,42R | Według reguł bota e tak: pierwsze dotknięcie strefy H1 46 840–47 027 (absorpcja 1032 BTC), miejsce do celu 5,9R, ocena B, ryzyko 150 USDT, 80×. Według Węża v2.0 nie: przeciw trendowi H4, bez CHoCH i potwierdzenia, zaraz po spadkowej świecy H1 08:00 (wolumen 2,26× MA20), stop tylko 0,1% pod knotem. | Delta przeciw pozycji w pierwszych 3 świecach M15 (−25,5 / −11,5 / −10,2%), potem głównie zgodna; OI 37 367 → 37 524; funding ok. +0,01% (przeciw long). Wyraźnego ostrzeżenia przed stopem nie było. | Hipoteza: stop 0,1% pod knotem świecy dotykającej jest za ciasny (koszt 0,35R, wybicie knotem). |
