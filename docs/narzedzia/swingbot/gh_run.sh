#!/usr/bin/env bash
# Pętla uruchamiana w GitHub Actions (.github/workflows/swingbot.yml), można ją też odpalić lokalnie.
# Dane bota (stan, dziennik, panel.json) żyją w gałęzi swingbot-data, zawsze jako jeden commit (nadpisywany), więc historia repozytorium nie puchnie.
# Zmienne: MINUTES (czas pętli, domyślnie 19), PAUSE (odstęp między krokami w s, domyślnie 120), PAUSE_POS (odstęp, gdy któryś bot ma otwartą pozycję, domyślnie 60), CONFIGS (katalog konfiguracji), BRANCH.
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd)                      # docs/narzedzia
CONFIGS=${CONFIGS:-$ROOT/swingbot/configs}
BRANCH=${BRANCH:-swingbot-data}
DANE=${DANE:-dane}
MINUTES=${MINUTES:-19}
PAUSE=${PAUSE:-120}
PAUSE_POS=${PAUSE_POS:-60}
CMD_BRANCH=${CMD_BRANCH:-feat/skaner-patternow}                   # gałąź z poleceniami nadzorcy
CMD_DIR=${CMD_DIR:-docs/narzedzia/swingbot/commands}

# Zapisane dane są jedyną kopią kont. Gdy nie da się ich pobrać, przebieg ma się zatrzymać, a nie założyć puste konta i nadpisać stare.
# Nową, pustą gałąź zakładamy tylko, gdy zdalne repozytorium odpowiedziało, że jej nie ma, i ktoś świadomie ustawił ALLOW_INIT=1.
prepare() {
  git worktree remove --force "$DANE" 2>/dev/null; git worktree prune     # lokalne ponowne uruchomienie; w GitHub Actions katalog jest zawsze świeży
  local i rc
  for i in 1 2 3 4 5; do
    git ls-remote --exit-code origin "refs/heads/$BRANCH" >/dev/null; rc=$?          # 0 = gałąź jest, 2 = na pewno jej nie ma, inny kod = błąd połączenia
    if [ "$rc" = 0 ] && git fetch -q origin "+refs/heads/$BRANCH"; then
      ZDALNY=$(git rev-parse FETCH_HEAD) && git worktree add -q -B "$BRANCH" "$DANE" "$ZDALNY"; return
    fi
    [ "$rc" = 2 ] && break
    echo "próba $i: nie pobrano gałęzi $BRANCH"; [ "$i" -lt 5 ] && sleep "${RETRY_PAUSE:-15}"
  done
  if [ "$rc" != 2 ]; then echo "nie pobrano zapisanych danych: przerywam, stare dane zostają bez zmian"; return 1; fi
  if [ "${ALLOW_INIT:-0}" != 1 ]; then echo "gałęzi $BRANCH nie ma: przerywam (świadomy start od zera: ALLOW_INIT=1)"; return 1; fi
  ZDALNY=
  git worktree add -q --detach "$DANE" && ( cd "$DANE" && git checkout -q --orphan "$BRANCH" && git rm -rfq . && printf '*/lock\n' > .gitignore )
}

otwarta_pozycja() {       # 0, gdy któryś bot ma otwartą pozycję (wtedy krok co PAUSE_POS, bo pozycję prowadzimy na świecach M1)
  python3 - "$DANE" <<'PY'
import glob, json, sys
for p in glob.glob(sys.argv[1] + '/*/state.json'):
    try:
        pos = json.load(open(p)).get('position')
        if pos and not pos.get('closed'): sys.exit(0)
    except Exception: pass
sys.exit(1)
PY
}

polecenia() {        # polecenia nadzorcy: commands/<bot>.json z gałęzi CMD_BRANCH -> <DANE>/<bot>/overrides.json (bot wykonuje każde po id, tylko 4 bezpieczne typy)
  git fetch -q --depth=1 origin "$CMD_BRANCH" 2>/dev/null || return 0
  git ls-tree --name-only FETCH_HEAD "$CMD_DIR/" 2>/dev/null | grep '\.json$' | while read -r f; do
    b=$(basename "$f" .json)
    if [ -d "$DANE/$b" ] && git show "FETCH_HEAD:$f" > "$DANE/$b/.overrides.tmp" 2>/dev/null; then mv "$DANE/$b/.overrides.tmp" "$DANE/$b/overrides.json"; else rm -f "$DANE/$b/.overrides.tmp"; fi
  done
}

publish() {         # nadpisuje tylko tę wersję danych, którą sami pobraliśmy albo wypchnęliśmy (--force-with-lease)
  local nowy teraz
  git -C "$DANE" add -A
  if git -C "$DANE" rev-parse -q --verify HEAD >/dev/null 2>&1; then git -C "$DANE" commit -q --amend --allow-empty -m "dane swingbota"; else git -C "$DANE" commit -q -m "dane swingbota"; fi
  nowy=$(git -C "$DANE" rev-parse -q --verify HEAD) || { echo "UWAGA: nie udało się zapisać danych"; return 0; }
  if git -C "$DANE" push -q --force-with-lease="refs/heads/$BRANCH:$ZDALNY" origin "HEAD:refs/heads/$BRANCH"; then ZDALNY=$nowy; return 0; fi
  echo "UWAGA: nie udało się wypchnąć danych"
  teraz=$(git ls-remote origin "refs/heads/$BRANCH" 2>/dev/null | cut -f1)
  [ "$teraz" = "$nowy" ] && ZDALNY=$nowy                    # wypchnięcie doszło, zgubiła się tylko odpowiedź
  return 0
}

prepare || { echo "nie udało się przygotować gałęzi danych"; exit 1; }
end=$((SECONDS + MINUTES * 60))
while true; do
  t0=$SECONDS
  polecenia
  python3 "$ROOT/run_swingbot.py" --configs "$CONFIGS" --out "$DANE" --once || echo "przebieg zakończył się błędem"
  PYTHONPATH="$ROOT" python3 "$ROOT/swingbot/panel_data.py" --out "$DANE" --configs "$CONFIGS" --dest "$DANE/panel.json" || echo "panel.json nie powstał"
  publish
  P=$PAUSE; otwarta_pozycja && P=$PAUSE_POS
  [ $((SECONDS + P)) -ge "$end" ] && break
  s=$((P - (SECONDS - t0))); [ "$s" -gt 0 ] && sleep "$s"
done
python3 "$ROOT/run_swingbot.py" --configs "$CONFIGS" --out "$DANE" --status | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"
