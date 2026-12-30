from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path

from browser_report import FROZE, FROZE_EXIT
from pictures import since_approved

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / ".verify"
PASSES = STATE / "passes.json"
REMEMBERED_PASSES = 30
CLOCK = STATE / "clock.json"
BASELINE = ROOT / "baseline.json"
WITH_BASELINE = {
    "structure",
    "no-comments-python",
    "no-comments-typescript",
    "backend-lint",
    "backend-types",
    "backend-unused-packages",
    "frontend-lint",
    "frontend-design",
    "frontend-types",
    "frontend-unused",
}
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
PY = [sys.executable]
UV = ["uv", "run", "--locked"]
BACKEND_INPUTS = ("backend/", "scripts/", "app.json")
FRONTEND_INPUTS = ("frontend/", "scripts/", "app.json", "backend/openapi.json")
CONTRACT_INPUTS = (
    *BACKEND_INPUTS,
    "frontend/src/lib/api/",
    "frontend/package.json",
    "frontend/pnpm-lock.yaml",
    "frontend/.pnpmfile.cjs",
)
INPUTS = {
    "no-comments-python": ("backend/", "scripts/"),
    "no-comments-typescript": FRONTEND_INPUTS,
    "backend-format": BACKEND_INPUTS,
    "backend-lint": BACKEND_INPUTS,
    "backend-types": BACKEND_INPUTS,
    "backend-imports": BACKEND_INPUTS,
    "backend-tests-fast": BACKEND_INPUTS,
    "api-contract": CONTRACT_INPUTS,
    "frontend-routes": FRONTEND_INPUTS,
    "frontend-format": FRONTEND_INPUTS,
    "frontend-lint": FRONTEND_INPUTS,
    "frontend-design": FRONTEND_INPUTS,
    "frontend-types": FRONTEND_INPUTS,
    "frontend-tests": FRONTEND_INPUTS,
}
TAIL_LINES = 40
DEFAULT_JOBS = 8
BUILD = "frontend-build"
PAGES = "browser-tests"
OPEN_THE_BUILD = {PAGES, "design-guide"}
AFTER_A_FREEZE = {
    FROZE_EXIT: "The browser froze. This is not a design problem, so do not change the design or the test. "
    "Run the check again. If it freezes every time, look for code in the page that never ends."
}
STOP_AND_TELL = "If the check itself is wrong, stop and tell the user instead of working around it."


@dataclass(frozen=True)
class Check:
    name: str
    modes: tuple[str, ...]
    cwd: Path
    command: list[str]
    hint: str
    after: tuple[str, ...] = ()
    inputs: tuple[str, ...] = ()
    hint_by_exit: dict[int, str] = field(default_factory=dict)
    tell: str = ""


def script(*names: str, paths: str = "") -> list[str]:
    scripts = json.loads((FRONTEND / "package.json").read_text()).get("scripts", {})
    for name in names:
        if name not in scripts:
            return ["pnpm", "--silent", name]
    lines = [scripts[name] for name in names]
    lines[-1] = f"{lines[-1]} {paths}"
    if len(lines) > 1:
        lines = ["status=0", *(f"{line} || status=1" for line in lines), "exit $status"]
    return ["sh", "-c", f'PATH="$PWD/node_modules/.bin:$PATH"; {"; ".join(lines)}']


def builtin_checks() -> list[Check]:
    fast = ("fast", "full")
    full = ("full",)
    checks = [
        Check(
            "structure",
            fast,
            ROOT,
            [*PY, "scripts/structure.py"],
            "Do what each message says: move or create the file it names, or build the design system first.",
        ),
        Check(
            "no-sample-data",
            full,
            ROOT,
            [*PY, "scripts/sample_data.py"],
            "Finish the feature: real data in place of the made-up data. If the user has not approved the screen yet, say so.",
        ),
        Check(
            "no-comments-python",
            fast,
            ROOT,
            [*PY, "scripts/no_comments.py"],
            "Delete the comment and make the code say it instead.",
        ),
        Check(
            "no-comments-typescript",
            fast,
            FRONTEND,
            script("no-comments"),
            "Delete the comment and make the code say it instead.",
        ),
        Check(
            "ratchet",
            fast,
            ROOT,
            [*PY, "scripts/ratchet.py"],
            "Undo the weakening and fix the cause.",
        ),
        Check(
            "backend-format",
            fast,
            BACKEND,
            [*UV, "ruff", "format", "--check", "."],
            "Run `make format`.",
        ),
        Check(
            "backend-lint",
            fast,
            BACKEND,
            [*UV, "ruff", "check", "--output-format=concise", "."],
            "Fix the code. Do not add `# noqa`.",
        ),
        Check(
            "backend-types",
            fast,
            BACKEND,
            [*UV, "mypy"],
            "Fix the types. Do not add `# type: ignore`.",
        ),
        Check(
            "backend-imports",
            fast,
            BACKEND,
            [*UV, "lint-imports"],
            "Features do not import each other, and core does not import features. Move shared code to app/core.",
        ),
        Check(
            "backend-tests-fast",
            ("fast",),
            BACKEND,
            [*UV, "pytest", "-q", "--tb=short", "-m", "not db"],
            "Fix the code. Change a test only when the requirement changed.",
        ),
        Check(
            "api-contract",
            fast,
            ROOT,
            [*PY, "scripts/contract.py"],
            "Run `make api-types` and keep the regenerated files.",
        ),
        Check(
            "frontend-routes",
            fast,
            ROOT,
            [*PY, "scripts/routes.py"],
            "Run `make routes` and keep the regenerated files.",
        ),
        Check(
            "frontend-format",
            fast,
            FRONTEND,
            script("format:check"),
            "Run `make format`.",
        ),
        Check(
            "frontend-lint",
            fast,
            FRONTEND,
            script("lint"),
            "Fix the code. Do not add a disable comment.",
        ),
        Check(
            "frontend-design",
            fast,
            FRONTEND,
            script("design-system", "design-rules", "own-look", "design-scan", paths="src index.html"),
            "Change the design as the message says. Do not hide the finding.",
        ),
        Check(
            "frontend-types",
            fast,
            FRONTEND,
            script("typecheck"),
            "Fix the types. Do not add `@ts-expect-error`.",
        ),
        Check(
            "frontend-tests",
            fast,
            FRONTEND,
            script("test"),
            "Fix the code. Change a test only when the requirement changed.",
        ),
        Check(
            "database",
            full,
            BACKEND,
            [*UV, "python", "../scripts/db.py", "ensure"],
            "Start Docker, or point DATABASE_URL at a running Postgres.",
        ),
        Check(
            "backend-tests",
            full,
            BACKEND,
            [*UV, "pytest", "-q", "--tb=short", "--cov=app", "--cov-report=xml", "--cov-report=term"],
            "Fix the code. Change a test only when the requirement changed.",
            after=("database", "backend-tests-fast"),
        ),
        Check(
            "backend-unused-packages",
            full,
            BACKEND,
            [*UV, "deptry", "."],
            "Declare the package in pyproject.toml, or remove the unused one.",
        ),
        Check(
            "frontend-unused",
            full,
            FRONTEND,
            script("knip"),
            "Delete the unused file, export or package, or start using it.",
        ),
        Check(
            BUILD,
            full,
            FRONTEND,
            script("bundle" if BASELINE.is_file() else "build"),
            "Fix the build error.",
            after=("frontend-types",),
        ),
        Check(
            PAGES,
            full,
            BACKEND,
            [*UV, "python", "../scripts/e2e.py"],
            "Fix the user flow. The trace is in frontend/test-results/pages.",
            after=("database", BUILD),
            hint_by_exit=AFTER_A_FREEZE,
            tell=FROZE,
        ),
        Check(
            "design-guide",
            full,
            BACKEND,
            [*UV, "python", "../scripts/e2e.py", "--guide"],
            "Fix the component or the pattern, or how the guide shows it. The pictures are in frontend/test-results/guide.",
            after=(BUILD,),
            hint_by_exit=AFTER_A_FREEZE,
            tell=FROZE,
        ),
        Check(
            "accepted-exceptions",
            full,
            ROOT,
            [*PY, "scripts/accept.py", "--unused"],
            "Delete the entry from accepted.json. The user agreed to an exception that is not there any more.",
            after=(PAGES, "design-guide"),
        ),
    ]
    checks = [replace(check, inputs=INPUTS.get(check.name, ())) for check in checks]
    return [against_baseline(check) for check in checks] if BASELINE.is_file() else checks


def against_baseline(check: Check) -> Check:
    if check.name not in WITH_BASELINE:
        return check
    inputs = (*check.inputs, BASELINE.name) if check.inputs else ()
    return replace(check, cwd=ROOT, command=[*PY, "scripts/baseline.py", "check", check.name], inputs=inputs)


def project_checks() -> list[Check]:
    path = ROOT / "verify.project.json"
    if not path.exists():
        return []
    entries = json.loads(path.read_text())
    earlier = [check.name for check in builtin_checks()]
    checks = []
    for entry in entries:
        checks.append(
            Check(
                entry["name"],
                tuple(entry.get("modes", ["full"])),
                ROOT / entry.get("cwd", "."),
                list(entry["command"]),
                entry.get("hint", ""),
                tuple(entry.get("after", earlier)),
                tuple(entry.get("inputs", ())),
            )
        )
        earlier = [*earlier, entry["name"]]
    return checks


def with_one_build(available: list[Check], selected: list[Check]) -> list[Check]:
    names = {check.name for check in selected}
    if names >= OPEN_THE_BUILD:
        names.add(BUILD)
    chosen = [check for check in available if check.name in names]
    if BUILD not in names:
        return chosen
    return [replace(check, command=[*check.command, "--built"]) if check.name in OPEN_THE_BUILD else check for check in chosen]


def git(*args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=False)


def fingerprint() -> str:
    if git("rev-parse", "--is-inside-work-tree").returncode != 0:
        return ""
    digest = hashlib.sha256()
    head = git("rev-parse", "--verify", "-q", "HEAD")
    digest.update(head.stdout)
    if head.returncode == 0:
        digest.update(git("diff", "HEAD", "--binary").stdout)
    untracked = git("ls-files", "--others", "--exclude-standard", "-z").stdout
    for raw in sorted(filter(None, untracked.split(b"\0"))):
        digest.update(raw)
        path = ROOT / os.fsdecode(raw)
        if path.is_file():
            digest.update(path.read_bytes())
    return digest.hexdigest()


def file_digests() -> dict[str, str] | None:
    listed = git("ls-files", "--cached", "--others", "--exclude-standard", "-z")
    if listed.returncode != 0:
        return None
    digests = {}
    for raw in filter(None, listed.stdout.split(b"\0")):
        name = os.fsdecode(raw)
        path = ROOT / name
        digests[name] = hashlib.sha1(path.read_bytes()).hexdigest() if path.is_file() else "missing"
    return digests


def input_key(check: Check, digests: dict[str, str]) -> str:
    setting = [check.command, str(check.cwd), os.environ.get("DATABASE_URL", "")]
    key = hashlib.sha256(json.dumps(setting).encode())
    for name in sorted(digests):
        if name.startswith(check.inputs):
            key.update(f"{name}\0{digests[name]}\0".encode())
    return key.hexdigest()


def read_passes() -> dict[str, list[str]]:
    try:
        stored = json.loads(PASSES.read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(stored, dict):
        return {}
    return {name: list(keys) for name, keys in stored.items() if isinstance(keys, list)}


def may_skip_unchanged(mode: str, only: list[str]) -> bool:
    fresh = os.environ.get("VERIFY_NO_CACHE") == "1" or bool(os.environ.get("CI"))
    return mode == "fast" and not only and not fresh


def retouch_files_edited_during_last_run(names: list[str]) -> float:
    try:
        began, ended = json.loads(CLOCK.read_text())
    except (OSError, ValueError):
        return 0.0
    first, last = int(began), int(ended or time.time())
    stamp = max(time.time(), last + 1)
    newest = 0.0
    for name in names:
        path = ROOT / name
        try:
            modified = int(path.stat().st_mtime)
        except OSError:
            continue
        if first <= modified <= last:
            os.utime(path, (stamp, stamp))
            newest = stamp
    return newest


def run_check(check: Check) -> tuple[int, float, str]:
    started = time.monotonic()
    try:
        done = subprocess.run(
            check.command,
            cwd=check.cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )
    except FileNotFoundError as missing:
        return 127, time.monotonic() - started, f"command not found: {missing.filename}"
    return done.returncode, time.monotonic() - started, done.stdout


def jobs() -> int:
    wanted = os.environ.get("VERIFY_JOBS", "")
    return max(1, int(wanted)) if wanted.isdigit() else min(os.cpu_count() or 2, DEFAULT_JOBS)


def run_together(selected: list[Check]) -> list[Future[tuple[int, float, str]]]:
    slots = threading.Semaphore(jobs())
    outcomes: dict[str, Future[tuple[int, float, str]]] = {}

    def run_when_ready(check: Check) -> tuple[int, float, str]:
        for name in check.after:
            earlier = outcomes.get(name)
            if earlier is not None and earlier.result()[0] != 0:
                return 1, 0.0, f"not run, because the check it depends on failed: {name}"
        with slots:
            return run_check(check)

    pool = ThreadPoolExecutor(max_workers=len(selected))
    for check in selected:
        outcomes[check.name] = pool.submit(run_when_ready, check)
    pool.shutdown(wait=False)
    return [outcomes[check.name] for check in selected]


def log_of(check: Check) -> Path:
    return STATE / f"{check.name}.log"


def worth_telling(check: Check, output: str) -> str:
    said = [line for line in output.splitlines() if check.tell and line.startswith(check.tell)]
    return said[-1] if said else ""


def report_failure(check: Check, code: int, output: str) -> None:
    lines = output.rstrip().splitlines()
    shown = lines[-TAIL_LINES:]
    if len(lines) > len(shown):
        log = log_of(check)
        log.write_text(output)
        print(f"       ... {len(lines) - len(shown)} earlier lines are in {log.relative_to(ROOT)}")
    for line in shown:
        print(f"       {line}")
    hint = check.hint_by_exit.get(code, check.hint)
    if hint:
        print(f"       What to do: {hint} {STOP_AND_TELL}")


def say_what_was_not_judged() -> None:
    changed, elsewhere = since_approved()
    print("No check can tell if a screen is good.")
    if changed:
        print(f"Changed since you approved them: {', '.join(changed)}. `make screen name={changed[0]}` shows old and new side by side.")
    if elsewhere:
        print(f"Approved on another computer or browser, so not compared: {', '.join(elsewhere)}")


def run(mode: str, only: list[str]) -> int:
    available = [*builtin_checks(), *project_checks()]
    selected = [c for c in available if (c.name in only if only else mode in c.modes)]
    unknown = sorted(set(only) - {c.name for c in available})
    if unknown or not selected:
        names = ", ".join(c.name for c in available)
        print(f"Unknown check: {', '.join(unknown) or '(none given)'}. Available: {names}")
        return 2
    selected = with_one_build(available, selected)
    STATE.mkdir(exist_ok=True)
    tree = fingerprint()
    started = time.monotonic()
    began = time.time()
    digests = file_digests()
    newest_stamp = retouch_files_edited_during_last_run(sorted(digests or {}))
    CLOCK.write_text(json.dumps([began, None]))
    keys = {c.name: input_key(c, digests) for c in selected if digests is not None and c.inputs}
    passes = read_passes()
    unchanged = {name for name, key in keys.items() if key in passes.get(name, [])} if may_skip_unchanged(mode, only) else set()
    to_run = [c for c in selected if c.name not in unchanged]
    outcomes = dict(zip((c.name for c in to_run), run_together(to_run), strict=True))
    results: list[dict[str, object]] = []
    for check in selected:
        log_of(check).unlink(missing_ok=True)
        if check.name in unchanged:
            results.append({"name": check.name, "exit": 0, "seconds": 0.0, "unchanged": True})
            print(f"ok     {check.name:<26} unchanged since it last passed", flush=True)
            continue
        code, seconds, output = outcomes[check.name].result()
        told = worth_telling(check, output) if code == 0 else ""
        results.append({"name": check.name, "exit": code, "seconds": round(seconds, 2), **({"note": told} if told else {})})
        print(f"{'ok  ' if code == 0 else 'FAIL'}   {check.name:<26} {seconds:5.1f}s", flush=True)
        if told:
            print(f"       {told}", flush=True)
        if check.name in keys:
            earlier = [key for key in passes.get(check.name, []) if key != keys[check.name]]
            passes[check.name] = [*earlier, keys[check.name]][-REMEMBERED_PASSES:] if code == 0 else earlier
        if code != 0:
            report_failure(check, code, output)
    if keys:
        PASSES.write_text(json.dumps(passes, indent=2, sort_keys=True) + "\n")
    total = time.monotonic() - started
    CLOCK.write_text(json.dumps([began, max(time.time(), newest_stamp)]))
    failed = [r["name"] for r in results if r["exit"] != 0]
    whole_run = not only
    record = {
        "mode": mode if whole_run else "partial",
        "ok": not failed,
        "tree": tree,
        "finished": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "seconds": round(total, 2),
        "checks": results,
    }
    (STATE / "last.json").write_text(json.dumps(record, indent=2) + "\n")
    green = STATE / "green"
    if whole_run and not failed and tree:
        green.write_text(tree + "\n")
    elif failed:
        green.unlink(missing_ok=True)
    if failed:
        print(f"\nNOT VERIFIED: {len(failed)} of {len(results)} checks failed in {total:.1f}s: {', '.join(failed)}")
        return 1
    skipped = f", {len(unchanged)} unchanged since they last passed" if unchanged else ""
    print(f"\n{len(results)} check{'' if len(results) == 1 else 's'} passed in {total:.1f}s ({record['mode']}{skipped}). Evidence: .verify/last.json")
    if PAGES in [check.name for check in selected]:
        say_what_was_not_judged()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the project's checks and record the result.")
    parser.add_argument("mode", choices=["fast", "full", "fingerprint", "list"])
    parser.add_argument("--only", default="", help="Comma-separated check names to run instead of a whole mode.")
    args = parser.parse_args()
    if args.mode == "fingerprint":
        print(fingerprint())
        return 0
    if args.mode == "list":
        for check in [*builtin_checks(), *project_checks()]:
            print(f"{check.name:<26} {'+'.join(check.modes)}")
        return 0
    only = [name.strip() for name in args.only.split(",") if name.strip()]
    return run(args.mode, only)


if __name__ == "__main__":
    sys.exit(main())
