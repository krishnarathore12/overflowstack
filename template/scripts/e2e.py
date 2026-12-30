from __future__ import annotations

import argparse
import importlib
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from accepted import found_on_pages
from browser_report import FROZE, FROZE_EXIT, Report, Test, counted, it_or_they, read_report
from sqlalchemy import make_url

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
LOG_FILE = ROOT / ".logs" / "e2e.jsonl"
RESULTS = FRONTEND / "test-results"
MOST_PLACES = 12
sys.path.insert(0, str(BACKEND))
get_settings = importlib.import_module("app.core.settings").get_settings


@dataclass(frozen=True)
class Suite:
    config: str
    results: Path
    needs_api: bool
    chosen: tuple[str, ...] = ()

    @property
    def report(self) -> Path:
        return self.results / "report.json"

    @property
    def again(self) -> Path:
        return self.results / "again"

    @property
    def first_time(self) -> Path:
        return self.results / "froze"

    def playwright(self, *extra: str) -> list[str]:
        return ["pnpm", "--silent", "exec", "playwright", "test", "--config", self.config, *self.chosen, *extra]


def suite_for(*, guide: bool, needs_api: bool, chosen: list[str]) -> Suite:
    if guide:
        return Suite("playwright.guide.config.ts", RESULTS / "guide", needs_api=False, chosen=tuple(chosen))
    return Suite("playwright.config.ts", RESULTS / "pages", needs_api=needs_api, chosen=tuple(chosen))


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def run(command: list[str], cwd: Path, env: dict[str, str]) -> int:
    return subprocess.run(command, cwd=cwd, env=env, check=False).returncode


def show_backend_logs(suite: Suite, results: Path) -> None:
    for path in sorted(results.glob("*/requests.json")) if suite.needs_api else []:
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


def list_failures(suite: Suite, report: Report | None) -> None:
    if report is None or not report.failed:
        return
    print(f"\n{counted(report.failed)} failed:")
    for test in report.failed:
        print(f"  {test.line}")
    places = {place.key: place for place, accepted in found_on_pages(suite.results.parent, suite.results.name) if not accepted}
    if places:
        print("\nWhat the design scan found:")
    for place in list(places.values())[:MOST_PLACES]:
        print(f"  {place.message}, on {place.page}")
    if len(places) > MOST_PLACES:
        print(f"  and {len(places) - MOST_PLACES} more")


def run_frozen_again(suite: Suite, env: dict[str, str]) -> tuple[int, Report | None]:
    chosen = ["--last-failed", "--last-failed-file", str(suite.results / ".last-run.json"), "--output", str(suite.again)]
    report = suite.again / suite.report.name
    again = {**env, **own_ports(), "PLAYWRIGHT_JSON_OUTPUT_FILE": str(report)}
    return run(suite.playwright(*chosen), FRONTEND, again), read_report(report)


def keep_both_results(suite: Suite) -> None:
    suite.first_time.mkdir(exist_ok=True)
    for folder in [path for path in suite.again.iterdir() if path.is_dir()]:
        current = suite.results / folder.name
        if current.is_dir():
            shutil.move(current, suite.first_time / folder.name)
        shutil.move(folder, current)


def after_a_freeze(suite: Suite, frozen: list[Test], unfinished: list[Test], env: dict[str, str]) -> int:
    print(f"\n{FROZE}{counted(frozen)}, so {it_or_they(frozen)} will run once more, in a new browser.", flush=True)
    code, report = run_frozen_again(suite, env)
    if code == 0 and report is not None and report.passed_all(unfinished):
        keep_both_results(suite)
        places = ", ".join(test.place for test in frozen)
        print(f"\n{FROZE}{counted(frozen)}, and {it_or_they(frozen)} passed the second time: {places}")
        return 0
    show_backend_logs(suite, suite.again)
    if code == 0:
        print("\nNot every one of those tests ran and passed the second time.")
    print(f"\n{FROZE}{counted(frozen)} the first time: {', '.join(test.place for test in frozen)}")
    list_failures(suite, report)
    return FROZE_EXIT if report is not None and report.only_froze else code or 1


def build() -> int:
    script = "bundle" if (ROOT / "baseline.json").is_file() else "build"
    return run(["pnpm", "--silent", script], FRONTEND, dict(os.environ))


def browser_tests(suite: Suite, env: dict[str, str]) -> int:
    suite.report.unlink(missing_ok=True)
    code = run(suite.playwright(), FRONTEND, env)
    if code == 0:
        return 0
    report = read_report(suite.report)
    if code == 1 and report is not None and report.only_froze:
        return after_a_freeze(suite, report.failed, report.unfinished, env)
    show_backend_logs(suite, suite.results)
    list_failures(suite, report)
    return code


def with_a_database(suite: Suite, env: dict[str, str]) -> int:
    LOG_FILE.unlink(missing_ok=True)
    name = f"app_e2e_{secrets.token_hex(4)}"
    url = make_url(get_settings().database_url).set(database=name)
    env = {**env, "LOG_FILE": str(LOG_FILE), "DATABASE_URL": url.render_as_string(hide_password=False)}
    database = [sys.executable, str(ROOT / "scripts" / "db.py")]
    if run([*database, "create", name], BACKEND, env) != 0:
        return 1
    try:
        if run(["uv", "run", "--locked", "alembic", "upgrade", "head"], BACKEND, env) != 0:
            return 1
        return browser_tests(suite, env)
    finally:
        run([*database, "drop", name], BACKEND, env)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the browser tests. Other words go to Playwright, such as e2e/notes.spec.ts.", allow_abbrev=False)
    parser.add_argument("--guide", action="store_true", help="Run the test of the design guide instead. It needs no database.")
    parser.add_argument("--without-api", action="store_true", help="Leave out the API and the database, for a page on made-up data.")
    parser.add_argument("--built", action="store_true", help="Use the build that is there.")
    args, chosen = parser.parse_known_args()
    suite = suite_for(guide=args.guide, needs_api=not args.without_api, chosen=chosen)
    if not args.built and (code := build()) != 0:
        return code
    env = {
        **os.environ,
        "PLAYWRIGHT_JSON_OUTPUT_FILE": str(suite.report),
        "WITHOUT_API": "" if suite.needs_api else "1",
        **own_ports(),
    }
    return with_a_database(suite, env) if suite.needs_api else browser_tests(suite, env)


if __name__ == "__main__":
    sys.exit(main())
