from __future__ import annotations

import argparse
import json
import re
import shutil
import socket
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from harness import REPO, copier_copy, generate, hook, make_stub, must, reset, run

NOTES_BACKEND = Path("backend/app/features/notes")
NOTES_FRONTEND = Path("frontend/src/features/notes")
SERVICE = NOTES_BACKEND / "service.py"
API_TS = NOTES_FRONTEND / "api.ts"
NOTES_PAGE = NOTES_FRONTEND / "components/notes-page.tsx"
NOTE_LIST = NOTES_FRONTEND / "components/note-list.tsx"
NOTES_EMPTY = NOTES_FRONTEND / "components/notes-empty.tsx"
NOTES_E2E = "frontend/e2e/notes.spec.ts"
Mutation = Callable[[Path], None]


@dataclass(frozen=True)
class Canary:
    name: str
    check: str
    mutate: Mutation
    expect: str


def append(relative: Path | str, text: str) -> Mutation:
    def mutate(project: Path) -> None:
        path = project / relative
        path.write_text(path.read_text() + text)

    return mutate


def prepend(relative: Path | str, text: str) -> Mutation:
    def mutate(project: Path) -> None:
        path = project / relative
        path.write_text(text + path.read_text())

    return mutate


def replace(relative: Path | str, old: str, new: str, every: bool = False) -> Mutation:
    def mutate(project: Path) -> None:
        path = project / relative
        source = path.read_text()
        if old not in source:
            message = f"canary is out of date: {old!r} not found in {relative}"
            raise SystemExit(message)
        path.write_text(source.replace(old, new) if every else source.replace(old, new, 1))

    return mutate


def create(relative: Path | str, text: str) -> Mutation:
    def mutate(project: Path) -> None:
        path = project / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    return mutate


def delete(relative: Path | str) -> Mutation:
    def mutate(project: Path) -> None:
        (project / relative).unlink()

    return mutate


def first_migration(project: Path) -> Path:
    return sorted((project / "backend/migrations/versions").glob("*.py"))[0]


def edit_old_migration(project: Path) -> None:
    path = first_migration(project)
    path.write_text(path.read_text() + "\nEDITED = True\n")


def second_head(project: Path) -> None:
    original = first_migration(project)
    source = original.read_text()
    revision = source.split('revision: str = "', 1)[1].split('"', 1)[0]
    body = (
        '"""fork"""\n\nrevision: str = "ffffffffffff"\n'
        f'down_revision: str | None = "{revision}"\n'
        "branch_labels = None\ndepends_on = None\n\n\n"
        "def upgrade() -> None:\n    pass\n\n\ndef downgrade() -> None:\n    pass\n"
    )
    (original.parent / "29990101_0000_ffffffffffff_fork.py").write_text(body)
    orphan = '"""orphan"""\n\nrevision: str = "eeeeeeeeeeee"\n' + body.split("\n", 3)[3].replace(
        "ffffffffffff", "eeeeeeeeeeee"
    )
    (original.parent / "29990101_0001_eeeeeeeeeeee_orphan.py").write_text(orphan)


def new_migration(*upgrade: str) -> Mutation:
    def mutate(project: Path) -> None:
        original = first_migration(project)
        revision = re.search(r"^revision\b[^=]*=\s*[\"']([0-9a-f]+)", original.read_text(), flags=re.MULTILINE)
        body = "".join(f"    {line}\n" for line in upgrade)
        (original.parent / "29990101_0002_dddddddddddd_next.py").write_text(
            "import sqlalchemy as sa\nfrom alembic import op\n\n"
            f'revision = "dddddddddddd"\ndown_revision = "{revision.group(1) if revision else ""}"\n\n\n'
            f"def upgrade() -> None:\n{body}\n\ndef downgrade() -> None:\n    pass\n"
        )

    return mutate


CANARIES = [
    Canary("backend type error", "backend-types", append(SERVICE, '\n\ndef broken() -> int:\n    return "text"\n'), "error"),
    Canary("frontend type error", "frontend-types", append(API_TS, "\nexport const wrong: number = 'text'\n"), "TS2322"),
    Canary("backend lint violation", "backend-lint", append(SERVICE, "\n\ndef risky(items: list[int] = []) -> None:\n    eval('1')\n"), "B006"),
    Canary(
        "unhandled promise",
        "frontend-lint",
        append(API_TS, "\nexport function leak(): void {\n  listNotes({ page: 1, q: '' })\n}\n"),
        "no-floating-promises",
    ),
    Canary(
        "raw fetch outside the API client",
        "frontend-lint",
        append(NOTES_FRONTEND / "hooks.ts", "\nexport const raw = (): Promise<Response> => fetch('/api/notes')\n"),
        "fetch",
    ),
    Canary("Python comment", "no-comments-python", append(SERVICE, "\n# explains a workaround\n"), "Comment found"),
    Canary(
        "Python docstring outside a route",
        "no-comments-python",
        replace(SERVICE, "title_contains: str) -> Page[Note]:\n", 'title_contains: str) -> Page[Note]:\n    """List notes."""\n'),
        "Docstring",
    ),
    Canary("TypeScript comment", "no-comments-typescript", append(API_TS, "\n// explains a workaround\n"), "Comment found"),
    Canary(
        "skipped test",
        "ratchet",
        replace(NOTES_BACKEND / "tests/test_api.py", "def test_list_is_empty", '@pytest.mark.skip(reason="later")\ndef test_list_is_empty'),
        "skipped or expected-to-fail Python test",
    ),
    Canary(
        "type: ignore added",
        "ratchet",
        append(SERVICE, '\nVALUE: int = "x"  # type: ignore[assignment]\n'),
        "type: ignore comment",
    ),
    Canary(
        "lint disable added",
        "ratchet",
        append(API_TS, "\n// oxlint-disable-next-line no-console\nconsole.log('x')\n"),
        "lint disable comment",
    ),
    Canary(
        "ast-grep silenced for a whole file",
        "ratchet",
        prepend(API_TS, "// ast-grep-ignore\n\n// explains a workaround\n"),
        "ast-grep suppression",
    ),
    Canary(
        "design detector silenced by a comment",
        "ratchet",
        append(API_TS, "\n// impeccable-disable side-tab\n"),
        "design detector suppression",
    ),
    Canary(
        "design detector silenced by an attribute",
        "ratchet",
        replace(NOTE_LIST, "<li ", '<li data-impeccable-ignore="side-tab" '),
        "design detector suppression",
    ),
    Canary("test file deleted", "ratchet", delete(NOTES_BACKEND / "tests/test_schemas.py"), "test file deleted"),
    Canary("frontend test narrowed with .only", "ratchet", replace(NOTES_FRONTEND / "notes.test.tsx", "test('says so", "test.only('says so"), "narrowed TypeScript test"),
    Canary("old migration edited", "ratchet", edit_old_migration, "migration already on the base branch"),
    Canary(
        "column renamed by dropping it",
        "ratchet",
        new_migration('op.add_column("notes", sa.Column("name", sa.Text()))', 'op.drop_column("notes", "title")'),
        "new migration deletes stored data",
    ),
    Canary(
        "table dropped with plain SQL",
        "ratchet",
        new_migration('op.execute("DROP TABLE notes")'),
        "new migration deletes stored data",
    ),
    Canary(
        "complexity limit raised",
        "ratchet",
        replace("backend/ruff-base.toml", "max-complexity = 10", "max-complexity = 30"),
        "threshold loosened",
    ),
    Canary(
        "route changed without regenerating types",
        "api-contract",
        replace(NOTES_BACKEND / "router.py", 'prefix="/notes"', 'prefix="/memos"'),
        "out of date",
    ),
    Canary(
        "core imports a feature",
        "backend-imports",
        append("backend/app/core/health.py", "\nfrom app.features.notes import service as leaked\n\nLEAKED = leaked\n"),
        "app.core",
    ),
    Canary("file outside the layout", "structure", create("backend/app/helpers.py", "VALUE = 1\n"), "outside the layout"),
    Canary(
        "feature on one side only",
        "structure",
        create("backend/app/features/orphans/__init__.py", ""),
        "exists in the backend but not",
    ),
    Canary(
        "browser test without a design scan",
        "structure",
        replace(NOTES_E2E, "await expectCleanDesign(page)", "await page.title()", every=True),
        "never scans the rendered design",
    ),
    Canary("merge conflict marker", "structure", append(".github/workflows/verify.yml", "\n<<<<<<< before updating\n"), "merge conflict marker"),
    Canary(
        "instructions file grows",
        "structure",
        append("AGENTS.md", "\n".join(f"- rule {n}" for n in range(12)) + "\n"),
        "Rules for agents live in checks",
    ),
    Canary(
        "skill grows into a rule book",
        "structure",
        append(".claude/skills/add-check/SKILL.md", "\n".join(f"- rule {n}" for n in range(80)) + "\n"),
        "Skills hold steps, not rules",
    ),
    Canary(
        "skill names a command that does not exist",
        "structure",
        replace(".claude/skills/review-ui/SKILL.md", "`make check ", "`make inspect "),
        "which does not exist",
    ),
    Canary(
        "behaviour broken in the frontend",
        "frontend-tests",
        replace(NOTES_EMPTY, "No notes yet.", "Nothing here."),
        "No notes yet.",
    ),
    Canary("raw colour", "frontend-design", replace(NOTES_EMPTY, "text-muted-foreground", "text-gray-400"), "no-raw-colors"),
    Canary(
        "raw colour inside cn()",
        "frontend-design",
        append(NOTE_LIST, "\nexport const Late = ({ on }: { on: boolean }) => <p className={cn('p-2', on && 'text-red-500')}>Late</p>\n"),
        "no-raw-colors",
    ),
    Canary("one-off size", "frontend-design", replace(NOTE_LIST, "py-3", "py-[13px]"), "no-arbitrary-sizes"),
    Canary(
        "card inside a card",
        "frontend-design",
        append(NOTE_LIST, "\nexport const Boxed = () => (\n  <Card>\n    <Card>Boxed</Card>\n  </Card>\n)\n"),
        "no-nested-cards",
    ),
    Canary(
        "small label above a heading",
        "frontend-design",
        replace(NOTES_PAGE, "      <h1", '      <p className="text-xs uppercase">Your</p>\n      <h1'),
        "no-kicker",
    ),
    Canary("emoji as an icon", "frontend-design", replace(NOTE_LIST, "Try again", "\U0001f504 Try again"), "no-emoji-icons"),
    Canary(
        "gradient text",
        "frontend-design",
        replace(NOTES_PAGE, "tracking-tight", "tracking-tight bg-gradient-to-r from-primary to-muted bg-clip-text text-transparent"),
        "gradient-text",
    ),
    Canary(
        "coloured bar down one side",
        "frontend-design",
        replace(NOTE_LIST, 'className="py-3 wrap-anywhere"', 'className="rounded-lg border-l-4 border-primary p-3"'),
        "side-tab",
    ),
    Canary(
        "clickable element that is not a button",
        "frontend-lint",
        replace(NOTE_LIST, "<li ", "<li onClick={() => undefined} "),
        "jsx-a11y",
    ),
    Canary(
        "dependency added without relocking",
        "backend-lint",
        replace("backend/pyproject.toml", "dependencies = [", 'dependencies = [\n    "humanize>=4",'),
        "lock",
    ),
    Canary(
        "model changed without a migration",
        "backend-tests",
        replace(
            NOTES_BACKEND / "models.py",
            "    created_at:",
            "    pinned: Mapped[bool] = mapped_column(default=False)\n    created_at:",
        ),
        "test_model_definitions_match_ddl",
    ),
    Canary("two migration heads", "backend-tests", second_head, "test_single_head_revision"),
    Canary(
        "route crashes on long input",
        "backend-tests",
        replace(SERVICE, "    note = Note(title=data.title)\n", "    note = Note(title=data.title * 3)\n"),
        "failed",
    ),
    Canary(
        "undeclared package imported",
        "backend-unused-packages",
        append(SERVICE, "\nimport starlette\n\nSTARLETTE = starlette\n"),
        "DEP003",
    ),
    Canary(
        "unused file and export",
        "frontend-unused",
        create("frontend/src/lib/leftover.ts", "export const leftover = 1\n"),
        "leftover",
    ),
    Canary(
        "saved notes are not listed",
        "browser-tests",
        replace(SERVICE, "    return paginate(session, statement, page)\n", "    paginate(session, statement, page)\n    return Page(items=[], pages=0)\n"),
        "survives a reload",
    ),
    Canary(
        "unreadable error message",
        "browser-tests",
        replace(NOTE_LIST, '<p role="alert">', '<p role="alert" className="text-muted">'),
        "low-contrast",
    ),
    Canary(
        "route added without regenerating the tree",
        "frontend-routes",
        create(
            "frontend/src/routes/about.tsx",
            "import { createFileRoute } from '@tanstack/react-router'\n\n"
            "export const Route = createFileRoute('/about')({ component: () => <h1>About</h1> })\n",
        ),
        "routeTree.gen.ts",
    ),
    Canary(
        "browser test that hides the backend log",
        "frontend-lint",
        replace(NOTES_E2E, "import { expect } from '@playwright/test'\n\nimport { test } from '../browser-test.ts'\n", "import { expect, test } from '@playwright/test'\n\n"),
        "'test' import from '@playwright/test'",
    ),
    Canary(
        "requests no longer logged",
        "backend-tests",
        replace("backend/app/main.py", '    application.middleware("http")(log_request)\n', ""),
        "test_request_log",
    ),
    Canary(
        "feature missing from the header",
        "browser-tests",
        replace("frontend/src/routes/__root.tsx", "              Notes\n", "              Home\n"),
        "can be opened from the header",
    ),
    Canary(
        "backend crash behind a browser test",
        "browser-tests",
        replace(SERVICE, "    note = Note(title=data.title)\n", '    if data.title.startswith("Buy milk"):\n        raise RuntimeError("planted crash")\n    note = Note(title=data.title)\n'),
        "RuntimeError: planted crash",
    ),
    Canary("long title runs off the screen", "browser-tests", replace(NOTE_LIST, " wrap-anywhere", ""), "text-overflow"),
]


def project_path(args: argparse.Namespace) -> Path:
    return Path(args.project).resolve()


def command_generate(args: argparse.Namespace) -> int:
    project = generate(project_path(args))
    for name in ("add-check", "build-feature", "review-ui"):
        codex = project / ".agents" / "skills" / name / "SKILL.md"
        claude = project / ".claude" / "skills" / name / "SKILL.md"
        if not codex.is_file() or not codex.samefile(claude):
            raise SystemExit(f"Codex and Claude Code must share the generated {name} skill")
    print(f"generated {project}")
    return 0


def command_green(args: argparse.Namespace) -> int:
    project = project_path(args)
    reset(project)
    started = time.monotonic()
    done = run(["make", args.target], project)
    print(done.stdout[-6000:])
    print(f"`make {args.target}` exited {done.returncode} in {time.monotonic() - started:.0f}s")
    return done.returncode


def command_canaries(args: argparse.Namespace) -> int:
    project = project_path(args)
    wanted = [c for c in CANARIES if not args.only or args.only in c.name or args.only == c.check]
    failures = []
    evidence = {}
    for canary in wanted:
        reset(project)
        canary.mutate(project)
        started = time.monotonic()
        done = run(["make", "check", f"name={canary.check}"], project)
        seconds = time.monotonic() - started
        output = done.stdout + done.stderr
        caught = done.returncode != 0 and canary.expect in output
        print(f"{'caught' if caught else 'MISSED'}  {canary.name:<44} {canary.check:<26} {seconds:5.1f}s")
        evidence[canary.name] = {"check": canary.check, "caught": caught, "seconds": round(seconds, 1), "output": output[-1800:]}
        if not caught:
            failures.append(canary.name)
            print(f"        expected a failure mentioning {canary.expect!r}; exit was {done.returncode}")
            print("        " + "\n        ".join(output.strip().splitlines()[-12:]))
    reset(project)
    if args.evidence:
        Path(args.evidence).write_text(json.dumps(evidence, indent=2) + "\n")
    print(f"\n{len(wanted) - len(failures)} of {len(wanted)} planted mistakes were caught")
    return 1 if failures else 0


def expect(condition: bool, label: str, detail: str = "") -> bool:
    print(f"{'pass' if condition else 'FAIL'}  {label}")
    if not condition and detail:
        print("        " + "\n        ".join(detail.strip().splitlines()[-10:]))
    return condition


def command_hooks(args: argparse.Namespace) -> int:
    project = project_path(args)
    reset(project)
    shutil.rmtree(project / ".verify", ignore_errors=True)
    results = []

    bad_py = project / SERVICE
    bad_py.write_text(bad_py.read_text() + "\n\ndef risky(items: list[int] = []) -> None:\n    eval('1')\n")
    done = hook(project, "post-edit.sh", {"tool_name": "Edit", "tool_input": {"file_path": str(bad_py)}})
    results.append(expect(done.returncode == 2 and "Lint errors" in done.stderr and "B006" in done.stderr, "per-edit hook: Python lint error exits 2 and names the rule", done.stderr + done.stdout))
    reset(project)

    done = hook(project, "post-edit.sh", {"tool_name": "Edit", "tool_input": {"file_path": str(project / SERVICE)}})
    results.append(expect(done.returncode == 0, "per-edit hook: clean Python file exits 0", done.stderr))

    commented = project / SERVICE
    commented.write_text(commented.read_text() + "\n# workaround\n")
    done = hook(project, "post-edit.sh", {"tool_name": "Edit", "tool_input": {"file_path": str(commented)}})
    results.append(expect(done.returncode == 2 and "Comment found" in done.stderr, "per-edit hook: Python comment exits 2", done.stderr + done.stdout))
    reset(project)

    bad_ts = project / API_TS
    bad_ts.write_text(bad_ts.read_text() + "\nexport function leak(): void {\n  listNotes({ page: 1, q: '' })\n}\n")
    started = time.monotonic()
    done = hook(project, "post-edit.sh", {"tool_name": "Write", "tool_input": {"file_path": str(bad_ts)}})
    results.append(expect(done.returncode == 2 and "no-floating-promises" in done.stderr, f"per-edit hook: unhandled promise exits 2 ({time.monotonic() - started:.1f}s)", done.stderr + done.stdout))
    reset(project)

    listed = project / NOTE_LIST
    original = listed.read_text()
    done = hook(project, "post-edit.sh", {"tool_name": "Edit", "tool_input": {"file_path": str(listed)}})
    results.append(expect(done.returncode == 0, "per-edit hook: clean component exits 0", done.stderr + done.stdout))
    for old, new, rule in (("divide-y", "divide-y text-gray-400", "no-raw-colors"), ('className="py-3 wrap-anywhere"', 'className="rounded-lg border-l-4 p-3"', "side-tab")):
        listed.write_text(original.replace(old, new))
        started = time.monotonic()
        done = hook(project, "post-edit.sh", {"tool_name": "Edit", "tool_input": {"file_path": str(listed)}})
        results.append(expect(done.returncode == 2 and "Design problems" in done.stderr and rule in done.stderr, f"per-edit hook: {rule} exits 2 as a design problem ({time.monotonic() - started:.1f}s)", done.stderr + done.stdout))
    reset(project)

    done = hook(project, "post-edit.sh", {"tool_name": "Edit", "tool_input": {"file_path": str(project / "missing.py")}})
    results.append(expect(done.returncode == 0, "per-edit hook: a file that no longer exists exits 0"))

    done = hook(project, "session-start.sh", {"hook_event_name": "SessionStart", "source": "startup"})
    context = ""
    if done.returncode == 0 and done.stdout.strip():
        context = json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"]
    results.append(expect("make verify-fast" in context and (project / ".verify/session-baseline").exists(), "session-start hook: lists the commands and records a baseline", done.stdout + done.stderr))

    with tempfile.TemporaryDirectory() as scratch:
        red = make_stub(Path(scratch) / "red", 1)
        green = make_stub(Path(scratch) / "green", 0)

        done = hook(project, "stop-gate.sh", {"stop_hook_active": False}, red)
        results.append(expect(done.returncode == 0 and not done.stdout.strip() and not (red / "calls").exists(), "stop hook: clean tree ends the turn without running anything", done.stdout))

        marker = project / SERVICE
        marker.write_text(marker.read_text() + "\nCHANGED = 1\n")
        blocks = []
        for attempt in range(1, 5):
            done = hook(project, "stop-gate.sh", {"stop_hook_active": attempt > 1}, red)
            blocks.append(done.returncode == 0 and json.loads(done.stdout or "{}").get("decision") == "block")
        results.append(expect(all(blocks), "stop hook: failing checks block the turn four times", done.stdout))
        results.append(expect("backend-lint" in done.stdout and "stop and say so" in done.stdout, "stop hook: the block carries the failure and the way out", done.stdout))

        done = hook(project, "stop-gate.sh", {"stop_hook_active": True}, red)
        released = json.loads(done.stdout or "{}")
        results.append(expect("decision" not in released and "NOT verified" in released.get("systemMessage", ""), "stop hook: the fifth failure ends the turn and tells the human", done.stdout))

        calls_before = len((red / "calls").read_text().splitlines())
        done = hook(project, "stop-gate.sh", {"stop_hook_active": False}, red)
        calls_after = len((red / "calls").read_text().splitlines())
        results.append(expect(calls_before == calls_after and "NOT verified" in done.stdout, "stop hook: an unchanged unverified tree is not re-run, only re-reported", done.stdout))

        marker.write_text(marker.read_text() + "CHANGED_AGAIN = 2\n")
        done = hook(project, "stop-gate.sh", {"stop_hook_active": False}, green)
        results.append(expect(done.returncode == 0 and not done.stdout.strip() and (green / "calls").exists(), "stop hook: passing checks end the turn silently", done.stdout))

        reset(project)
        marker.write_text(marker.read_text() + "\nPREEXISTING = 1\n")
        hook(project, "session-start.sh", {"hook_event_name": "SessionStart", "source": "startup"})
        (green / "calls").unlink(missing_ok=True)
        done = hook(project, "stop-gate.sh", {"stop_hook_active": False}, green)
        results.append(expect(done.returncode == 0 and not (green / "calls").exists(), "stop hook: changes that predate the session do not trigger a run on a question-only turn", done.stdout))
    reset(project)
    shutil.rmtree(project / ".verify", ignore_errors=True)
    print(f"\n{sum(results)} of {len(results)} hook behaviours confirmed (outside Claude Code, with sample input)")
    return 0 if all(results) else 1


def fast_run(project: Path) -> tuple[int, float, str]:
    started = time.monotonic()
    done = run(["make", "verify-fast"], project)
    return done.returncode, time.monotonic() - started, done.stdout + done.stderr


def command_cache(args: argparse.Namespace) -> int:
    project = project_path(args)
    reset(project)
    shutil.rmtree(project / ".verify", ignore_errors=True)
    listed = run(["make", "check"], project).stdout
    fast_checks = {line.split()[0] for line in listed.splitlines() if "fast" in line.split()[-1]}
    results = []

    code, seconds, output = fast_run(project)
    results.append(expect(code == 0 and "unchanged" not in output, f"first quick run executes every check ({seconds:.1f}s)", output))
    timings = []
    for _ in range(5):
        code, seconds, output = fast_run(project)
        timings.append(seconds)
    skipped = output.count("unchanged since it last passed")
    results.append(expect(code == 0 and skipped >= 12 and max(timings) < 1.0, f"repeat runs with nothing changed skip {skipped} checks and take {min(timings):.2f} to {max(timings):.2f}s", output))

    edited = project / SERVICE
    edited.write_text(edited.read_text().replace("def list_notes(session: Session,", "def list_notes(session: Session, /,"))
    code, seconds, output = fast_run(project)
    reran_backend = not re.search(r"backend-types\s+unchanged", output)
    kept_frontend = bool(re.search(r"frontend-tests\s+unchanged", output))
    results.append(expect(code == 0 and reran_backend and kept_frontend, f"a backend edit reruns the backend checks only ({seconds:.2f}s)", output))
    reset(project)

    edited = project / NOTES_EMPTY
    edited.write_text(edited.read_text().replace("No notes yet.", "No notes yet. "))
    code, seconds, output = fast_run(project)
    reran_frontend = not re.search(r"frontend-tests\s+unchanged", output)
    kept_backend = bool(re.search(r"backend-types\s+unchanged", output))
    results.append(expect(reran_frontend and kept_backend, f"a frontend edit reruns the frontend checks only ({seconds:.2f}s)", output))
    reset(project)

    missed = []
    wanted = [c for c in CANARIES if c.check in fast_checks]
    for canary in wanted:
        reset(project)
        fast_run(project)
        canary.mutate(project)
        code, seconds, output = fast_run(project)
        if not (code != 0 and f"FAIL   {canary.check}" in output and canary.expect in output):
            missed.append(canary.name)
            print(f"MISSED  {canary.name} ({canary.check})")
            print("        " + "\n        ".join(output.strip().splitlines()[-12:]))
    results.append(expect(not missed, f"{len(wanted) - len(missed)} of {len(wanted)} planted mistakes still fail the quick run right after a skipped, passing run", ", ".join(missed)))

    reset(project)
    code, seconds, output = fast_run(project)
    results.append(expect(code == 0, f"undoing the mistake passes again ({seconds:.2f}s)", output))

    fresh = {"VERIFY_NO_CACHE": "1"}
    router = project / NOTES_BACKEND / "router.py"
    stale_passes, stale_failures = 0, 0
    for _ in range(4):
        original = router.read_text()
        router.write_text(original.replace('prefix="/notes"', 'prefix="/memos"'))
        broken = run(["make", "check", "name=api-contract"], project)
        router.write_text(original)
        mended = run(["make", "verify-fast"], project, env=fresh)
        stale_failures += int(broken.returncode == 0 or mended.returncode != 0)
        service = project / SERVICE
        good = service.read_text()
        service.write_text(good.replace(") -> Note:", ") -> Nope:"))
        wrong = run(["make", "verify-fast"], project, env=fresh)
        service.write_text(good)
        stale_passes += int(wrong.returncode == 0 or "backend-types" not in wrong.stdout.split("NOT VERIFIED")[-1])
        run(["make", "verify-fast"], project, env=fresh)
    results.append(expect(stale_failures == 0 and stale_passes == 0, "same-size edits made and undone within a second never leave a stale result (4 rounds)", f"stale failures {stale_failures}, stale passes {stale_passes}"))
    done = run(["make", "verify-fast"], project, env={"VERIFY_NO_CACHE": "1"})
    results.append(expect(done.returncode == 0 and "unchanged" not in done.stdout, "VERIFY_NO_CACHE=1 runs every check", done.stdout))
    done = run(["make", "verify-fast"], project, env={"CI": "true"})
    results.append(expect(done.returncode == 0 and "unchanged" not in done.stdout, "CI runs every check", done.stdout))
    print(f"\n{sum(results)} of {len(results)} skip-if-unchanged behaviours confirmed")
    return 0 if all(results) else 1


def command_update(args: argparse.Namespace) -> int:
    results = []
    with tempfile.TemporaryDirectory() as scratch:
        template = Path(scratch) / "template-repo"
        project = Path(scratch) / "project"
        excluded = ["node_modules", ".venv", "__pycache__", ".verify", "dist", ".git", "*.tsbuildinfo", ".pytest_cache", ".mypy_cache", ".ruff_cache", "coverage", "test-results"]
        must(["rsync", "-a", *[f"--exclude={name}" for name in excluded], f"{REPO}/", f"{template}/"], REPO)
        must(["git", "init", "-q", "-b", "main"], template)
        must(["git", "add", "-A"], template)
        must(["git", "commit", "-q", "-m", "first release"], template)
        must(["git", "tag", "v0.1.0"], template)

        copier_copy(template, project, name="Update Probe")
        must(["git", "init", "-q", "-b", "main"], project)
        must(["git", "add", "-A"], project)
        must(["git", "commit", "-q", "--no-verify", "-m", "generated"], project)
        answers = (project / ".copier-answers.yml").read_text()
        results.append(expect("v0.1.0" in answers, "the generated project records the template version", answers))

        makefile = project / "Makefile"
        makefile.write_text(makefile.read_text() + "\nhello: ## A project-owned command\n\t@echo hello\n")
        service = project / SERVICE
        service.write_text(service.read_text() + "\nPROJECT_CHANGE = 1\n")
        must(["git", "commit", "-qa", "--no-verify", "-m", "project changes"], project)

        owned = template / "template" / "verify.mk"
        owned.write_text(owned.read_text() + "\nnew-in-v2: ## Added by the template\n\t@echo new\n")
        sample = template / "template" / SERVICE
        sample.write_text(sample.read_text() + "\nTEMPLATE_CHANGE = 2\n")
        must(["git", "commit", "-qa", "-m", "second release"], template)
        must(["git", "tag", "v0.2.0"], template)

        updated = run(["uvx", "copier", "update", "--defaults"], project)
        results.append(expect(updated.returncode == 0, "copier update runs", updated.stdout + updated.stderr))
        results.append(expect("new-in-v2" in (project / "verify.mk").read_text(), "a template-owned file receives the new rule"))
        results.append(expect("hello:" in makefile.read_text(), "the project-owned Makefile keeps its own command"))
        after = service.read_text()
        results.append(expect("PROJECT_CHANGE" in after and "TEMPLATE_CHANGE" not in after, "application code is left alone"))
        results.append(expect("v0.2.0" in (project / ".copier-answers.yml").read_text(), "the recorded template version moves forward"))
        structure = run([sys.executable, "scripts/structure.py"], project)
        results.append(expect("merge conflict marker" not in structure.stdout, "no merge conflict markers after the update", structure.stdout))
        rejects = [str(p) for p in project.rglob("*.rej")]
        results.append(expect(not rejects, "no rejected hunks left behind", "\n".join(rejects)))
    print(f"\n{sum(results)} of {len(results)} update behaviours confirmed")
    return 0 if all(results) else 1


def own_environment(project: Path) -> dict[str, str]:
    must([sys.executable, "scripts/environment.py"], project, {"DATABASE_URL": ""})
    return dict(line.split("=", 1) for line in (project / ".env").read_text().splitlines())


def command_isolation(_: argparse.Namespace) -> int:
    results = []
    with tempfile.TemporaryDirectory() as scratch:
        first, second = Path(scratch) / "one" / "my-app", Path(scratch) / "two" / "my-app"
        for project in (first, second):
            copier_copy(REPO, project)
        ours, theirs = own_environment(first), own_environment(second)
        shared = [name for name in ours if ours[name] == theirs[name]]
        results.append(expect(not shared, "two folders with the same name share no port, password, database or container", str(shared)))
        results.append(expect(ours["DB_PORT"] in ours["DATABASE_URL"] and ours["DB_PASSWORD"] in ours["DATABASE_URL"], "the database address uses the folder's own port and password"))
        results.append(expect((first / ".env").stat().st_mode & 0o077 == 0, "only the owner can read .env"))

        kept = (first / ".env").read_text() + "MINE=1\n"
        (first / ".env").write_text(kept)
        own_environment(first)
        results.append(expect((first / ".env").read_text() == kept, "an .env that exists is left alone"))

        (first / ".env").unlink()
        results.append(expect(own_environment(first) == ours, "a deleted .env comes back the same, so the database still opens"))

        (first / ".env").unlink()
        with socket.create_server(("127.0.0.1", int(ours["DB_PORT"]))):
            moved = own_environment(first)
        results.append(expect(moved["DB_PORT"] != ours["DB_PORT"], "a port that is taken is skipped"))

        (second / ".env").unlink()
        server = "postgresql+psycopg://me@db.example/mine"
        must([sys.executable, "scripts/environment.py"], second, {"DATABASE_URL": server})
        results.append(expect(f"DATABASE_URL={server}\n" in (second / ".env").read_text(), "a DATABASE_URL set by the user is remembered"))
    print(f"\n{sum(results)} of {len(results)} isolation behaviours confirmed")
    return 0 if all(results) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Self-tests for the overflowstack template.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, handler in (("generate", command_generate), ("green", command_green), ("canaries", command_canaries), ("hooks", command_hooks), ("cache", command_cache)):
        sub = commands.add_parser(name)
        sub.add_argument("project")
        sub.set_defaults(handler=handler)
        if name == "green":
            sub.add_argument("--target", default="verify")
        if name == "canaries":
            sub.add_argument("--only", default="")
            sub.add_argument("--evidence", default="")
    commands.add_parser("update").set_defaults(handler=command_update)
    commands.add_parser("isolation").set_defaults(handler=command_isolation)
    args = parser.parse_args()
    return int(args.handler(args))


if __name__ == "__main__":
    sys.exit(main())
