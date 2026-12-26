from __future__ import annotations

import importlib
import json
import os
import secrets
import socket
import subprocess
import sys
from pathlib import Path

from sqlalchemy import make_url

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
LOG_FILE = ROOT / ".logs" / "e2e.jsonl"
sys.path.insert(0, str(BACKEND))
get_settings = importlib.import_module("app.core.settings").get_settings


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def run(command: list[str], cwd: Path, env: dict[str, str]) -> int:
    return subprocess.run(command, cwd=cwd, env=env, check=False).returncode


def show_backend_logs() -> None:
    for path in sorted((FRONTEND / "test-results").glob("*/requests.json")):
        failure = json.loads(path.read_text())
        print(f"\nWhat the backend logged during '{failure['title']}':", flush=True)
        if not failure["ids"]:
            print("No request reached the backend.")
            continue
        wanted = ["--source", "e2e", "--request", ",".join(failure["ids"])]
        subprocess.run([sys.executable, str(ROOT / "scripts" / "logs.py"), *wanted], check=False)


def main() -> int:
    LOG_FILE.unlink(missing_ok=True)
    name = f"app_e2e_{secrets.token_hex(4)}"
    url = make_url(get_settings().database_url).set(database=name)
    api_port = str(free_port())
    env = {
        **os.environ,
        "LOG_FILE": str(LOG_FILE),
        "DATABASE_URL": url.render_as_string(hide_password=False),
        "API_PORT": api_port,
        "API_COMMAND": f"cd ../backend && uv run uvicorn app.main:app --port {api_port}",
        "WEB_PORT": str(free_port()),
        "BROWSER_DEBUGGING_PORT": str(free_port()),
    }
    database = [sys.executable, str(ROOT / "scripts" / "db.py")]
    if run([*database, "create", name], BACKEND, env) != 0:
        return 1
    try:
        if run(["uv", "run", "--locked", "alembic", "upgrade", "head"], BACKEND, env) != 0:
            return 1
        failed = run(["pnpm", "--silent", "e2e", *sys.argv[1:]], FRONTEND, env)
        if failed:
            show_backend_logs()
        return failed
    finally:
        run([*database, "drop", name], BACKEND, env)


if __name__ == "__main__":
    sys.exit(main())
