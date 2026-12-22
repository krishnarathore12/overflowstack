from __future__ import annotations

import hashlib
import os
import re
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"
FIRST_DB_PORT = 15_000
FIRST_API_PORT = 20_000
FIRST_WEB_PORT = 25_000
SLOTS = 5_000
HOST = "127.0.0.1"


def is_free(port: int) -> bool:
    with socket.socket() as probe:
        probe.settimeout(0.2)
        if probe.connect_ex((HOST, port)) == 0:
            return False
    with socket.socket() as probe:
        try:
            probe.bind((HOST, port))
        except OSError:
            return False
    return True


def ports_for(slot: int) -> tuple[int, int, int]:
    return FIRST_DB_PORT + slot, FIRST_API_PORT + slot, FIRST_WEB_PORT + slot


def choose_ports(seed: int) -> tuple[int, int, int]:
    for step in range(SLOTS):
        ports = ports_for((seed + step) % SLOTS)
        if all(is_free(port) for port in ports):
            return ports
    message = "No free ports between 15000 and 29999."
    raise SystemExit(message)


def settings_for(folder: Path) -> dict[str, str]:
    digest = hashlib.sha256(str(folder).encode()).hexdigest()
    db_port, api_port, web_port = choose_ports(int(digest[:8], 16))
    password = digest[8:32]
    name = re.sub(r"[^a-z0-9]+", "-", folder.name.lower()).strip("-") or "app"
    own_database = f"postgresql+psycopg://app:{password}@localhost:{db_port}/app"
    return {
        "COMPOSE_PROJECT_NAME": f"{name}-{digest[-6:]}",
        "DB_PORT": str(db_port),
        "DB_PASSWORD": password,
        "DATABASE_URL": os.environ.get("DATABASE_URL") or own_database,
        "API_PORT": str(api_port),
        "WEB_PORT": str(web_port),
    }


def main() -> int:
    if ENV_FILE.exists():
        print("Keeping the .env that is already here.")
        return 0
    settings = settings_for(ROOT)
    ENV_FILE.write_text("".join(f"{name}={value}\n" for name, value in settings.items()))
    ENV_FILE.chmod(0o600)
    print(f"Wrote .env: website on port {settings['WEB_PORT']}, API on {settings['API_PORT']}.")
    if os.environ.get("DATABASE_URL"):
        print("The database is the one in your DATABASE_URL.")
    else:
        print(f"This folder has its own Postgres, on port {settings['DB_PORT']}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
