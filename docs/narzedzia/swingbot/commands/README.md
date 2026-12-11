# Polecenia nadzorcy (Claude) dla botów na GitHubie

Pliki `<nazwa_bota>.json` w tym katalogu (gałąź `feat/skaner-patternow`) są kopiowane przez `gh_run.sh` do katalogu bota przed każdym krokiem i wykonywane przez silnik jako `overrides.json`.
Format i zasady: `../SUPERVISOR.md`. Każde polecenie ma `id` (wykonuje się raz), `ts` (czas wydania w ms; `close_now` i `set_stop` starsze niż 30 minut są pomijane) i `reason`.
Dozwolone tylko cztery typy: `veto_entry`, `pause`, `close_now`, `set_stop` (tylko w stronę zysku). Nie ma polecenia otwarcia pozycji ani zmiany zasad.
Tylko papier. Pliki są publiczne razem z repozytorium.
