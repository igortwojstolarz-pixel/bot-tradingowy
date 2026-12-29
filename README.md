# bot-tradingowy

Autonomiczny bot do daytradingu altów na perpach USDT na **Bitget**, oparty na
[Freqtrade](https://www.freqtrade.io) (panel FreqUI, powiadomienia w Telegramie).

> **Status: tryb testowy (dry-run).** Bot nie ma kluczy API i nie handluje prawdziwymi
> pieniędzmi. Przejście na prawdziwy kapitał tylko po backteście, min. 4–8 tygodniach
> dry-runu i świadomej decyzji właściciela. To nie jest porada inwestycyjna:
> bot może stracić cały kapitał.

## Strategia `AltyTydzien`

Plik: [`user_data/strategies/AltyTydzien.py`](user_data/strategies/AltyTydzien.py)

1. **Czy grać** – analiza raz dziennie o 07:00 UTC (08:00 czasu polskiego zimą), tylko pon–pt.
   Kierunek z ceny BTC względem otwarcia tygodnia; BTC musi być min. 1% od otwarcia.
2. **Wybór par** – perpy USDT z obrotem 24 h ≥ 5 mln USDT i ≥ 61 dniami historii, bez BTC, ETH,
   stablecoinów i złota, bez par z poprzedniej analizy. Ranking z trzech miar: pozycja w zakresie
   20 dni, odległość od EMA20 D1 w ATR, wynik 30 dni względem BTC. Grane 3 najlepsze.
3. **Wejście i wyjście** – po rynku; stop za ostatnim fraktalem H1 + 0,5 ATR H1 (1–2,5 ATR H1),
   wystawiony na giełdzie; bez celu, zamknięcie po 48 h.
4. **Wielkość pozycji** – ryzyko analizy 2% kapitału × mnożnik zmienności BTC (0,5–2), po równo
   na 3 pary. Dźwignia maks. 3x, margines izolowany.
5. **Limit spadku kapitału** – ustala zespół (klucz `limit_obsuniecia` w configu, brak = bez
   limitu). Backtest pokazuje też wariant z limitem 40% (`user_data/config.limit40.json`).

## Złoto na MetaTrader 5

Osobny bot: **[GoldGrid](mt5/README.md)**, siatka na XAUUSD z twardym stopem, domyślnie tylko na konto demo.

## Struktura

| Ścieżka | Co to jest |
| --- | --- |
| `user_data/config.json` | konfiguracja wspólna: Bitget futures, dry-run 100 USDT, lista par |
| `user_data/config.backtest.json` | nakładka do backtestu (stała lista par) |
| `user_data/config.private.example.json` | wzór pliku z sekretami (tylko na serwerze, nigdy w repo) |
| `scripts/make_pairlist.py` | lista płynnych perpów Bitget do backtestu |
| `tests/` | testy logiki na sztucznych danych (w tym brak zaglądania w przyszłość) i pełny backtest offline na sztucznych danych |
| `.github/workflows/backtest.yml` | backtest na danych Bitget uruchamiany z zakładki Actions |
| `docker-compose.yml` | uruchomienie bota na własnym komputerze lub ręcznie |
| `deploy/`, `.github/workflows/serwer.yml` | serwer Hetzner stawiany z GitHuba, bot na żywo |

## Backtest

Zakładka **Actions → backtest → Run workflow**. Wynik: podsumowanie w widoku uruchomienia
i pliki do pobrania („wyniki-backtestu”).

Ograniczenia: lista par to pary płynne dziś (wynik zawyżony), poślizg nie jest modelowany,
opłata domyślnie 0,06% za stronę, funding liczony z danych Bitget.

## Serwer (Hetzner, bez Twojego komputera)

Serwer stawia workflow **Actions → serwer → Run workflow**. Sekrety wpisujesz tylko w
**Settings → Secrets and variables → Actions** (nigdy na czacie ani w repo). Repozytorium jest
publiczne, więc workflow nie wypisuje adresu IP ani kluczy; IP przychodzi na Telegram.

| Sekret | Skąd |
| --- | --- |
| `HCLOUD_TOKEN` | console.hetzner.cloud → projekt → Security → API Tokens (Read & Write) |
| `TELEGRAM_TOKEN` | @BotFather → `/newbot` |
| `TELEGRAM_CHAT_ID` | @userinfobot → liczba „Id” |
| `BITGET_KEY`, `BITGET_SECRET`, `BITGET_PASSWORD` | klucz API subkonta Bitget: tylko handel futures, bez wypłat, Bind IP = adres z Telegrama |

Kolejność:

1. Sekrety Hetznera i Telegrama → workflow z akcją **adres-ip** → adres IP przychodzi na Telegram.
2. Klucz API Bitget na subkoncie z tym IP → trzy sekrety Bitget.
3. Workflow z akcją **utworz** i trybem **na-zywo** (albo **na-niby**). Po ok. 5 minutach bot pisze
   na Telegramie, że działa.

Jak to działa: serwer CX33 bez otwartych portów i bez SSH, dysk 10 GB na bazę transakcji, logi
i config z sekretami (przetrwa odtworzenie serwera), stały adres IPv4, kopie zapasowe Hetznera.
Co 5 minut serwer sam pobiera gałąź `main`, więc wdrożenie nowej wersji = scalenie PR.
Zmiana sekretów albo trybu = ponowne **utworz** (serwer powstaje od nowa, dane i IP zostają;
stopy otwartych pozycji czekają na giełdzie). Pliki: `deploy/`, `scripts/przygotuj_serwer.py`.

## Zasady bezpieczeństwa

- Klucz API Bitget: tylko handel futures, **bez wypłat**, z blokadą na IP serwera, najlepiej na
  osobnym subkoncie z samym kapitałem bota.
- Sekrety tylko w `user_data/config.private.json` na serwerze (plik jest w `.gitignore`).
- Zmiany kodu tylko przez pull request; serwer wdraża wyłącznie gałąź `main`.
- Ryzyko (wielkość pozycji, dźwignia, limit spadku) ustala zespół; stałe są subkonto, klucz bez
  wypłat, stop na giełdzie i przycisk STOP.
