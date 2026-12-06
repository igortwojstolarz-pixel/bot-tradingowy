"""Testy plików serwera: config z sekretami i cloud-init (bez internetu, sztuczne sekrety)."""

import base64
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "user_data" / "strategies"))

import przygotuj_serwer as P  # noqa: E402

ENV = {
    "BITGET_KEY": "bg_test_key ",
    "BITGET_SECRET": "test_secret",
    "BITGET_PASSWORD": "test_pass",
    "TELEGRAM_TOKEN": "123:abc",
    "TELEGRAM_CHAT_ID": "42",
}


def test_brakujace_sekrety():
    assert P.brakujace(ENV) == []
    assert P.brakujace({**ENV, "BITGET_KEY": " "}) == ["BITGET_KEY"]


@pytest.mark.parametrize("tryb,dry", [("na-zywo", False), ("na-niby", True)])
def test_tryb(tryb, dry):
    cfg = P.private_config(ENV, tryb)
    assert cfg["dry_run"] is dry
    assert cfg["exchange"]["key"] == "bg_test_key"
    assert len(cfg["api_server"]["jwt_secret_key"]) >= 32


def test_zly_tryb():
    with pytest.raises(ValueError):
        P.private_config(ENV, "live")


def test_cloud_init_zawiera_config():
    cfg = P.private_config(ENV, "na-zywo")
    text = P.cloud_init(cfg)
    assert text.startswith("#cloud-config")
    assert "__" not in text.replace("__init__", "")
    b64 = re.search(r"content: (\S+)\n", text).group(1)
    assert json.loads(base64.b64decode(b64)) == cfg
    assert P.REPO_URL in text


def test_config_przechodzi_walidacje_freqtrade():
    """Połączony config.json + config z sekretami musi przejść schemat Freqtrade."""
    pytest.importorskip("freqtrade")
    from freqtrade.configuration.config_validation import validate_config_schema
    from freqtrade.misc import deep_merge_dicts

    base = json.loads((ROOT / "user_data" / "config.json").read_text())
    for tryb in ("na-zywo", "na-niby"):
        merged = deep_merge_dicts(P.private_config(ENV, tryb), json.loads(json.dumps(base)))
        validate_config_schema(merged)


class _Cfg:
    def __init__(self, config):
        self.config = config


def test_limit_obsuniecia_z_configu():
    pytest.importorskip("freqtrade")
    import AltyTydzien as S

    prot = S.AltyTydzien.protections.fget
    assert prot(_Cfg({})) == []
    assert prot(_Cfg({"limit_obsuniecia": None})) == []
    p = prot(_Cfg({"limit_obsuniecia": 0.4}))
    assert p[0]["method"] == "MaxDrawdown" and p[0]["max_allowed_drawdown"] == 0.4


def test_cloud_init_to_poprawny_yaml():
    yaml = pytest.importorskip("yaml")
    doc = yaml.safe_load(P.cloud_init(P.private_config(ENV, "na-niby")))
    assert any(f["path"] == "/usr/local/bin/igorstraders-aktualizuj" for f in doc["write_files"])
    assert doc["runcmd"][-1] == "/usr/local/bin/igorstraders-aktualizuj --wymus"
