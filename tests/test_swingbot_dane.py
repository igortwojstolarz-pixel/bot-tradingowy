"""gh_run.sh: nieudane pobranie zapisanych danych nie może założyć pustych kont ani nadpisać starych danych."""
import os, shutil, subprocess
from pathlib import Path
import pytest

SKRYPT = Path(__file__).resolve().parents[1] / 'docs/narzedzia/swingbot/gh_run.sh'
STUB = '''import sys, os
a = sys.argv; out = a[a.index('--out') + 1]; os.makedirs(out + '/bot', exist_ok=True)
if '--once' in a:
    p = out + '/bot/state.json'; n = int(open(p).read()) if os.path.exists(p) else 0
    open(p, 'w').write(str(n + 1))
'''

def git(cwd, *a): return subprocess.run(['git', *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

@pytest.fixture
def repo(tmp_path):
    zd = tmp_path / 'zdalne.git'; r = tmp_path / 'r'; git(tmp_path, 'init', '-q', '--bare', str(zd)); git(tmp_path, 'init', '-q', '-b', 'main', str(r))
    git(r, 'config', 'user.name', 't'); git(r, 'config', 'user.email', 't@t'); n = r / 'docs/narzedzia'; (n / 'swingbot').mkdir(parents=True)
    shutil.copy(SKRYPT, n / 'swingbot/gh_run.sh'); (n / 'run_swingbot.py').write_text(STUB); (n / 'swingbot/panel_data.py').write_text('')
    git(r, 'add', '-A'); git(r, 'commit', '-qm', 'x'); git(r, 'remote', 'add', 'origin', str(zd)); git(r, 'push', '-q', 'origin', 'main')
    git(r, 'checkout', '-q', '--orphan', 'swingbot-data'); git(r, 'rm', '-rfq', '.'); (r / 'bot').mkdir(); (r / 'bot/state.json').write_text('41')
    git(r, 'add', '-A'); git(r, 'commit', '-qm', 'dane'); git(r, 'push', '-q', 'origin', 'swingbot-data'); git(r, 'checkout', '-q', 'main'); git(r, 'branch', '-qD', 'swingbot-data')
    return r, zd

def uruchom(r, **env):
    return subprocess.run(['bash', 'docs/narzedzia/swingbot/gh_run.sh'], cwd=r, capture_output=True, text=True, env={**os.environ, 'MINUTES': '0', 'RETRY_PAUSE': '0', **env})

def stan(zd): return git(zd, 'show', 'swingbot-data:bot/state.json')

def test_zwykly_przebieg_kontynuuje_konto(repo):
    r, zd = repo; assert uruchom(r).returncode == 0; assert stan(zd) == '42'; assert uruchom(r).returncode == 0; assert stan(zd) == '43'

def test_blad_pobrania_zatrzymuje_i_nie_rusza_danych(repo, tmp_path):
    """fetch pada, a push działa: dokładnie ten układ zerował konta"""
    r, zd = repo; b = tmp_path / 'bin'; b.mkdir(); prawdziwy = shutil.which('git')
    (b / 'git').write_text(f'#!/bin/bash\nif [ "$1" = fetch ]; then exit 128; fi\nexec {prawdziwy} "$@"\n'); (b / 'git').chmod(0o755)
    w = uruchom(r, PATH=f'{b}:{os.environ["PATH"]}'); assert w.returncode == 1, w.stdout; assert stan(zd) == '41'

def test_brak_galezi_wymaga_zgody(repo):
    r, zd = repo; git(zd, 'branch', '-D', 'swingbot-data'); assert uruchom(r).returncode == 1
    assert uruchom(r, ALLOW_INIT='1').returncode == 0; assert stan(zd) == '1'
