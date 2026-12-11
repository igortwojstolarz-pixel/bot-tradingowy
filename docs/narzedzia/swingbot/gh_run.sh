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

prepare() {
  git worktree remove --force "$DANE" 2>/dev/null; git worktree prune     # lokalne ponowne uruchomienie; w GitHub Actions katalog jest zawsze świeży
  if git fetch -q origin "$BRANCH" 2>/dev/null; then
    git worktree add -q -B "$BRANCH" "$DANE" FETCH_HEAD
  else
    git worktree add -q --detach "$DANE"
    ( cd "$DANE" && git checkout -q --orphan "$BRANCH" && git rm -rfq . && printf '*/lock\n' > .gitignore )
  fi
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

publish() {
  ( cd "$DANE" || exit 1
    git add -A
    if git rev-parse -q --verify HEAD >/dev/null 2>&1; then git commit -q --amend --allow-empty -m "dane swingbota" ; else git commit -q -m "dane swingbota"; fi
    git push -q --force origin "HEAD:refs/heads/$BRANCH" ) || echo "UWAGA: nie udało się wypchnąć danych"
}

prepare || { echo "nie udało się przygotować gałęzi danych"; exit 1; }
end=$((SECONDS + MINUTES * 60))
while true; do
  t0=$SECONDS
  python3 "$ROOT/run_swingbot.py" --configs "$CONFIGS" --out "$DANE" --once || echo "przebieg zakończył się błędem"
  PYTHONPATH="$ROOT" python3 "$ROOT/swingbot/panel_data.py" --out "$DANE" --configs "$CONFIGS" --dest "$DANE/panel.json" || echo "panel.json nie powstał"
  publish
  P=$PAUSE; otwarta_pozycja && P=$PAUSE_POS
  [ $((SECONDS + P)) -ge "$end" ] && break
  s=$((P - (SECONDS - t0))); [ "$s" -gt 0 ] && sleep "$s"
done
python3 "$ROOT/run_swingbot.py" --configs "$CONFIGS" --out "$DANE" --status | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"
