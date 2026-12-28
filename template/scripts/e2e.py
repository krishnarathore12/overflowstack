from __future__ import annotations

import importlib
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
from pathlib import Path

from browser_report import FROZE, FROZE_EXIT, Report, Test, counted, it_or_they, read_report
from sqlalchemy import make_url

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
LOG_FILE = ROOT / ".logs" / "e2e.jsonl"
RESULTS = FRONTEND / "test-results"
REPORT = RESULTS / "report.json"
AGAIN = RESULTS / "again"
FIRST_TIME = RESULTS / "froze"
sys.path.insert(0, str(BACKEND))
get_settings = importlib.import_module("app.core.settings").get_settings


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def run(command: list[str], cwd: Path, env: dict[str, str]) -> int:
    return subprocess.run(command, cwd=cwd, env=env, check=False).returncode


def show_backend_logs(results: Path) -> None:
    for path in sorted(results.glob("*/requests.json")):
        failure = json.loads(path.read_text())
        print(f"\nWhat the backend logged during '{failure['title']}':", flush=True)
        if not failure["ids"]:
            print("No request reached the backend.")
            continue
        wanted = ["--source", "e2e", "--request", ",".join(failure["ids"])]
        subprocess.run([sys.executable, str(ROOT / "scripts" / "logs.py"), *wanted], check=False)


def own_ports() -> dict[str, str]:
    api_port = str(free_port())
    return {
        "API_PORT": api_port,
        "API_COMMAND": f"cd ../backend && uv run uvicorn app.main:app --port {api_port}",
        "WEB_PORT": str(free_port()),
        "BROWSER_DEBUGGING_PORT": str(free_port()),
    }


def list_failures(report: Report | None) -> None:
    if report is None or not report.failed:
        return
    print(f"\n{counted(report.failed)} failed:")
    for test in report.failed:
        print(f"  {test.line}")


def run_frozen_again(env: dict[str, str]) -> tuple[int, Report | None]:
    chosen = ["--last-failed", "--last-failed-file", str(RESULTS / ".last-run.json"), "--output", str(AGAIN)]
    again = {**env, **own_ports(), "PLAYWRIGHT_JSON_OUTPUT_FILE": str(AGAIN / REPORT.name)}
    code = run(["pnpm", "--silent", "exec", "playwright", "test", *sys.argv[1:], *chosen], FRONTEND, again)
    return code, read_report(AGAIN / REPORT.name)


def keep_both_results() -> None:
    FIRST_TIME.mkdir(exist_ok=True)
    for folder in [path for path in AGAIN.iterdir() if path.is_dir()]:
        current = RESULTS / folder.name
        if current.is_dir():
            shutil.move(current, FIRST_TIME / folder.name)
        shutil.move(folder, current)


def after_a_freeze(frozen: list[Test], unfinished: list[Test], env: dict[str, str]) -> int:
    print(f"\n{FROZE}{counted(frozen)}, so {it_or_they(frozen)} will run once more, in a new browser.", flush=True)
    code, report = run_frozen_again(env)
    if code == 0 and report is not None and report.passed_all(unfinished):
        keep_both_results()
        places = ", ".join(test.place for test in frozen)
        print(f"\n{FROZE}{counted(frozen)}, and {it_or_they(frozen)} passed the second time: {places}")
        return 0
    show_backend_logs(AGAIN)
    if code == 0:
        print("\nNot every one of those tests ran and passed the second time.")
    print(f"\n{FROZE}{counted(frozen)} the first time: {', '.join(test.place for test in frozen)}")
    list_failures(report)
    return FROZE_EXIT if report is not None and report.only_froze else code or 1


def browser_tests(env: dict[str, str]) -> int:
    REPORT.unlink(missing_ok=True)
    tests = "e2e-bundle" if (ROOT / "baseline.json").is_file() else "e2e"
    code = run(["pnpm", "--silent", tests, *sys.argv[1:]], FRONTEND, env)
    if code == 0:
        return 0
    report = read_report(REPORT)
    if code == 1 and report is not None and report.only_froze:
        return after_a_freeze(report.failed, report.unfinished, env)
    show_backend_logs(RESULTS)
    list_failures(report)
    return code


def main() -> int:
    LOG_FILE.unlink(missing_ok=True)
    name = f"app_e2e_{secrets.token_hex(4)}"
    url = make_url(get_settings().database_url).set(database=name)
    env = {
        **os.environ,
        "LOG_FILE": str(LOG_FILE),
        "DATABASE_URL": url.render_as_string(hide_password=False),
        "PLAYWRIGHT_JSON_OUTPUT_FILE": str(REPORT),
        **own_ports(),
    }
    database = [sys.executable, str(ROOT / "scripts" / "db.py")]
    if run([*database, "create", name], BACKEND, env) != 0:
        return 1
    try:
        if run(["uv", "run", "--locked", "alembic", "upgrade", "head"], BACKEND, env) != 0:
            return 1
        return browser_tests(env)
    finally:
        run([*database, "drop", name], BACKEND, env)


if __name__ == "__main__":
    sys.exit(main())
