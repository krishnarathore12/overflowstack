from __future__ import annotations

import argparse
import importlib
import re
import subprocess
import sys
import time
from pathlib import Path

from sqlalchemy import URL, create_engine, make_url, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import NullPool

ROOT = Path(__file__).resolve().parent.parent
WAIT_SECONDS = 60
sys.path.insert(0, str(ROOT / "backend"))
get_settings = importlib.import_module("app.core.settings").get_settings


def server_url() -> URL:
    return make_url(get_settings().database_url)


def admin_execute(statement: str, parameters: dict[str, str] | None = None) -> list[tuple[object, ...]]:
    engine = create_engine(
        server_url().set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        poolclass=NullPool,
        connect_args={"connect_timeout": 3},
    )
    try:
        with engine.connect() as connection:
            result = connection.execute(text(statement), parameters or {})
            return [tuple(row) for row in result] if result.returns_rows else []
    finally:
        engine.dispose()


def reachable() -> bool:
    try:
        admin_execute("SELECT 1")
    except OperationalError:
        return False
    return True


def checked(name: str) -> str:
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", name):
        message = f"database name must be lowercase letters, digits and underscores: {name!r}"
        raise SystemExit(message)
    return name


def create(name: str) -> None:
    exists = admin_execute("SELECT 1 FROM pg_database WHERE datname = :name", {"name": name})
    if not exists:
        admin_execute(f'CREATE DATABASE "{checked(name)}"')


def drop(name: str) -> None:
    admin_execute(f'DROP DATABASE IF EXISTS "{checked(name)}" WITH (FORCE)')


def ensure() -> int:
    if not reachable():
        print("Postgres is not answering at DATABASE_URL; starting it with Docker Compose.")
        started = subprocess.run(["docker", "compose", "up", "-d", "--wait", "db"], cwd=ROOT, check=False)
        if started.returncode != 0:
            print("Could not start Postgres. Start Docker, or point DATABASE_URL at a running server. "
                  "If another program took the port, delete .env and run `make setup`.")
            return 1
        deadline = time.monotonic() + WAIT_SECONDS
        while not reachable():
            if time.monotonic() > deadline:
                print(f"Postgres did not answer within {WAIT_SECONDS} seconds.")
                return 1
            time.sleep(1)
    create(server_url().database or "app")
    print(f"Postgres is ready at {server_url().render_as_string(hide_password=True)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Start, check, create and drop Postgres databases.")
    parser.add_argument("action", choices=["ensure", "ping", "create", "drop"])
    parser.add_argument("name", nargs="?", default="")
    args = parser.parse_args()
    if args.action == "ensure":
        return ensure()
    if args.action == "ping":
        return 0 if reachable() else 1
    if not args.name:
        parser.error(f"{args.action} needs a database name")
    if args.action == "create":
        create(args.name)
    else:
        drop(args.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
