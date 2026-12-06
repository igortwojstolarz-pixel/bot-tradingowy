"""
Składa pliki dla serwera z sekretów GitHuba (zmienne środowiskowe workflow „serwer”).

  python scripts/przygotuj_serwer.py <tryb> <plik_wyjsciowy>

tryb: na-zywo | na-niby
Wynik: plik cloud-init dla Hetznera z zaszytym config.private.json (base64).
Nic nie wypisuje na ekran poza komunikatami bez sekretów.
"""

import base64
import json
import os
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "deploy" / "cloud-init.yml.tpl"
REPO_URL = "https://github.com/igortwojstolarz-pixel/bot-tradingowy.git"

WYMAGANE = ["BITGET_KEY", "BITGET_SECRET", "BITGET_PASSWORD", "TELEGRAM_TOKEN", "TELEGRAM_CHAT_ID"]


def brakujace(env: dict) -> list[str]:
    return [k for k in WYMAGANE if not env.get(k, "").strip()]


def private_config(env: dict, tryb: str) -> dict:
    if tryb not in ("na-zywo", "na-niby"):
        raise ValueError(f"nieznany tryb: {tryb}")
    return {
        "bot_name": "igorstraders",
        "dry_run": tryb == "na-niby",
        "dry_run_wallet": 25,
        "exchange": {
            "key": env["BITGET_KEY"].strip(),
            "secret": env["BITGET_SECRET"].strip(),
            "password": env["BITGET_PASSWORD"].strip(),
        },
        "telegram": {
            "enabled": True,
            "token": env["TELEGRAM_TOKEN"].strip(),
            "chat_id": env["TELEGRAM_CHAT_ID"].strip(),
            "notification_settings": {
                "status": "on",
                "warning": "on",
                "startup": "on",
                "entry": "on",
                "entry_fill": "silent",
                "entry_cancel": "silent",
                "exit": "on",
                "exit_fill": "silent",
                "exit_cancel": "on",
                "protection_trigger": "on",
                "protection_trigger_global": "on",
                "show_candle": "off",
                "strategy_msg": "on",
            },
        },
        # na przyszłość (strona igorstraders), na razie wyłączone
        "api_server": {
            "enabled": False,
            "listen_ip_address": "127.0.0.1",
            "listen_port": 8080,
            "jwt_secret_key": secrets.token_hex(32),
            "ws_token": secrets.token_hex(32),
            "username": "igor",
            "password": secrets.token_urlsafe(24),
        },
    }


def cloud_init(config: dict) -> str:
    b64 = base64.b64encode(json.dumps(config, ensure_ascii=False, indent=2).encode()).decode()
    text = TEMPLATE.read_text()
    assert "__CONFIG_B64__" in text and "__REPO_URL__" in text
    return text.replace("__CONFIG_B64__", b64).replace("__REPO_URL__", REPO_URL)


def main() -> int:
    tryb, out = sys.argv[1], Path(sys.argv[2])
    brak = brakujace(dict(os.environ))
    if brak:
        print("Brakuje sekretów w GitHubie: " + ", ".join(brak))
        return 1
    out.write_text(cloud_init(private_config(dict(os.environ), tryb)))
    out.chmod(0o600)
    print(f"Plik cloud-init gotowy, tryb: {tryb}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
