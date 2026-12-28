from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from harness import CARGO_BIN, REPO, copier_copy, generate, hook, is_rust, make_stub, must, reset, run, script

NOTES_BACKEND = Path("backend/app/features/notes")
NOTES_FRONTEND = Path("frontend/src/features/notes")
SERVICE = NOTES_BACKEND / "service.py"
API_TS = NOTES_FRONTEND / "api.ts"
NOTES_PAGE = NOTES_FRONTEND / "components/notes-page.tsx"
NOTE_LIST = NOTES_FRONTEND / "components/note-list.tsx"
NOTES_EMPTY = NOTES_FRONTEND / "components/notes-empty.tsx"
NOTE_FORM = NOTES_FRONTEND / "components/note-form.tsx"
NOTE_SCREEN = NOTES_FRONTEND / "components/note-extra.tsx"
COMPONENTS = Path("frontend/src/components")
UI = COMPONENTS / "ui"
ROW_LIST = COMPONENTS / "patterns/row-list.tsx"
APP_HEADER = COMPONENTS / "patterns/app-header.tsx"
HINT = COMPONENTS / "patterns/hint.tsx"
PAGE_HEADER = COMPONENTS / "patterns/page-header.tsx"
STYLES = "frontend/src/index.css"
NOTES_E2E = "frontend/e2e/notes.spec.ts"
NOTES_CRATE = Path("backend/crates/features/notes")
RUST_SERVICE = NOTES_CRATE / "src/service.rs"
RUST_ROUTES = NOTES_CRATE / "src/routes.rs"
RUST_API = Path("backend/crates/api/src/lib.rs")
RUST_MIGRATION = "backend/migrations/20261129215600_create_notes.up.sql"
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


def replace_once(source: str, old: str, new: str, relative: Path | str, every: bool = False) -> str:
    if old not in source:
        message = f"canary is out of date: {old!r} not found in {relative}"
        raise SystemExit(message)
    return source.replace(old, new) if every else source.replace(old, new, 1)


def replace(relative: Path | str, old: str, new: str, every: bool = False) -> Mutation:
    def mutate(project: Path) -> None:
        path = project / relative
        path.write_text(replace_once(path.read_text(), old, new, relative, every))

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


def empty_python_tests(project: Path) -> None:
    path = project / NOTES_BACKEND / "tests/test_api.py"
    body = r"(def test_\w+\([^)]*\) -> None:\n)(?:    .*\n|\n(?=    ))+"
    path.write_text(re.sub(body, r"\1    assert True\n", path.read_text()))


def empty_rust_tests(project: Path) -> None:
    path = project / NOTES_CRATE / "src/tests/schemas.rs"
    path.write_text(re.sub(r"\bassert(_eq|_ne)?!\((?:[^;]|\n)*?\);", "assert!(true);", path.read_text()))


PROOFS = Path("backend/crates/rules/proofs/Rules")
PAGING = "backend/crates/rules/src/paging.rs"
UNFINISHED = "  apply WP.spec_mono (page_count_value total)\n  intro pages h\n  omega\n"


def wrong_page_count(project: Path) -> None:
    replace(PROOFS / "Extraction/Funs.lean", "  else full + 1#u64", "  else ok full")(project)
    replace(PAGING, "full + 1", "full")(project)


def prove_by_axiom(project: Path) -> None:
    path = PROOFS / "Verification/Paging.lean"
    replace(path, UNFINISHED, "  exact (cheat 0).elim\n")(project)
    replace(path, "namespace Proofs\n", "namespace Proofs\n\naxiom cheat (n : Nat) : False\n")(project)


def screen(body: str, imports: str = "") -> Mutation:
    return create(NOTE_SCREEN, f"{imports}\nexport function NoteExtra() {{\n  return {body}\n}}\n")


def drop_from_dark(name: str) -> Mutation:
    def mutate(project: Path) -> None:
        path = project / STYLES
        light, dark = path.read_text().split("\n.dark {", 1)
        kept = "".join(line for line in dark.splitlines(keepends=True) if not line.strip().startswith(f"--{name}:"))
        if kept == dark:
            message = f"canary is out of date: --{name} not found in the .dark block of {STYLES}"
            raise SystemExit(message)
        path.write_text(f"{light}\n.dark {{{kept}")

    return mutate


def copy_folder(source: Path | str, target: Path | str) -> Mutation:
    def mutate(project: Path) -> None:
        shutil.copytree(project / source, project / target, dirs_exist_ok=True)

    return mutate


def feature_by_hand(backend: Path | str) -> Mutation:
    def mutate(project: Path) -> None:
        copy_folder(backend, Path(backend).parent / "invoices")(project)
        copy_folder(NOTES_FRONTEND, NOTES_FRONTEND.parent / "invoices")(project)
        shutil.copy(project / NOTES_E2E, project / "frontend/e2e/invoices.spec.ts")

    return mutate


def plant_class_in_ts(project: Path) -> None:
    create(NOTES_FRONTEND / "styles.ts", "export const box = 'rounded-xl bg-muted p-4'\n")(project)
    screen("<div className={box} />", "import { box } from '../styles'\n")(project)


UI_IMPORT = "import { Button } from '@/components/ui/button'\n"
DESIGN_SYSTEM_CANARIES = [
    Canary("hand-made button in a screen", "frontend-design", screen('<button type="button">Save</button>'), "no-raw-controls"),
    Canary(
        "hand-made button in shared components",
        "frontend-design",
        create(COMPONENTS / "save-button.tsx", 'export function SaveButton() {\n  return <button type="button">Save</button>\n}\n'),
        "no-raw-controls",
    ),
    Canary(
        "hand-made button in a pattern",
        "frontend-design",
        append(ROW_LIST, '\nexport function RowAction() {\n  return <button type="button">Open</button>\n}\n'),
        "no-raw-controls",
    ),
    Canary("direct Radix import", "frontend-design", screen("<Switch.Root />", "import { Switch } from 'radix-ui'\n"), "no-ui-libraries"),
    Canary(
        "Radix re-exported from a .ts file",
        "frontend-design",
        create("frontend/src/lib/switch.ts", "export { Switch } from 'radix-ui'\n"),
        "no-ui-libraries-ts",
    ),
    Canary("own card made from a div", "frontend-design", screen('<div className="rounded-xl border p-4 shadow-sm">Hi</div>'), "no-own-look"),
    Canary(
        "shared Button restyled in a screen",
        "frontend-design",
        replace(NOTE_FORM, '<Button type="submit" disabled', '<Button type="submit" className="rounded-full" disabled'),
        "no-own-look",
    ),
    Canary(
        "class inside cn()",
        "frontend-design",
        screen("<div className={cn('p-2', 'bg-muted')} />", "import { cn } from '@/lib/utils'\n"),
        "no-own-look",
    ),
    Canary("class in a template string", "frontend-design", screen("<div className={`p-2 bg-muted`} />"), "no-own-look"),
    Canary(
        "class kept in a .ts file",
        "frontend-design",
        plant_class_in_ts,
        "no-built-class-names",
    ),
    Canary(
        "class kept in a constant in a screen",
        "frontend-design",
        create(NOTE_SCREEN, "const box = 'rounded-xl bg-muted p-4'\n\nexport const NoteExtra = () => <div className={box} />\n"),
        "no-built-class-names",
    ),
    Canary(
        "class picked from a map in a screen",
        "frontend-design",
        create(NOTE_SCREEN, "const tones = { calm: 'bg-muted', loud: 'bg-primary' }\n\nexport const NoteExtra = ({ loud }: { loud: boolean }) => <div className={tones[loud ? 'loud' : 'calm']} />\n"),
        "no-built-class-names",
    ),
    Canary("look passed through a tone prop", "frontend-design", screen('<Hint tone="bg-muted text-foreground">Saved</Hint>', "import { Hint } from '@/components/patterns/hint'\n"), "no-own-look"),
    Canary("hand-drawn SVG in a screen", "frontend-design", screen('<svg viewBox="0 0 10 10" aria-hidden="true" />'), "no-inline-svg"),
    Canary("hover colour", "frontend-design", screen('<div className="p-2 hover:bg-muted" />'), "no-own-look"),
    Canary("inline style", "frontend-design", screen("<div style={{ color: 'red' }} />"), "no-inline-style"),
    Canary("div acting as a button", "frontend-lint", screen('<div role="button" tabIndex={0}>Save</div>'), "jsx-a11y"),
    Canary(
        "createElement('button')",
        "frontend-design",
        create(NOTE_SCREEN, "import { createElement } from 'react'\n\nexport const NoteExtra = () => createElement('button')\n"),
        "no-create-element",
    ),
    Canary(
        "class name built from pieces",
        "frontend-design",
        create(NOTE_SCREEN, "const side = 'bg'\n\nexport const NoteExtra = () => <div className={`${side}-muted`} />\n"),
        "no-built-class-names",
    ),
    Canary(
        "new file in ui that is not a shadcn component",
        "frontend-design",
        create(UI / "fancy-card.tsx", f"{UI_IMPORT}\nexport const FancyCard = () => <Button>Fancy</Button>\n"),
        "fancy-card.tsx: not a shadcn component",
    ),
    Canary(
        "shadcn component missing from the guide",
        "frontend-design",
        create(UI / "switch.tsx", "import { Switch as SwitchPrimitive } from 'radix-ui'\n\nexport const Switch = SwitchPrimitive.Root\n"),
        "switch.tsx: not shown in the design guide",
    ),
    Canary(
        "pattern missing from the guide",
        "frontend-design",
        create(COMPONENTS / "patterns/save-bar.tsx", f"{UI_IMPORT}\nexport const SaveBar = () => <Button>Save</Button>\n"),
        "save-bar.tsx: not shown in the design guide",
    ),
    Canary(
        "own piece exported from a shadcn file",
        "frontend-design",
        append(UI / "card.tsx", "\nexport function StatCard() {\n  return <Card>1</Card>\n}\n"),
        "exports StatCard besides the parts of card",
    ),
    Canary(
        "component kept in the ui hooks folder",
        "frontend-design",
        create(UI / "hooks/stat-card.tsx", "export const StatCard = () => null\n"),
        "holds only the hooks shadcn adds",
    ),
    Canary(
        "class of its own in index.css",
        "frontend-design",
        append(STYLES, "\n.fancy-card {\n    border-radius: 2rem;\n}\n"),
        "makes a class of its own",
    ),
    Canary("palette switched back on", "frontend-design", replace(STYLES, "    --color-*: initial;\n", ""), "Tailwind's own colours are switched on"),
    Canary(
        "one of Tailwind's colours brought back",
        "frontend-design",
        replace(STYLES, "    --color-white: #fff;\n", "    --color-white: #fff;\n    --color-pink-500: oklch(0.65 0.24 354);\n"),
        "--color-pink-500 brings back",
    ),
    Canary("main colour without a dark value", "frontend-design", drop_from_dark("primary"), "--primary has no dark (.dark) value"),
    Canary(
        "default controls no longer match",
        "browser-tests",
        replace(UI / "input.tsx", '"h-8 w-full', '"h-10 w-full'),
        "Tune the other components in src/components/ui to match",
    ),
]

SHARED_CANARIES = [
    Canary("stylesheet beside a screen", "frontend-design", create(NOTES_FRONTEND / "components/notes.css", ".row { color: red; }\n"), "styled outside the design system"),
    Canary("made-up data left behind a screen", "no-sample-data", create(NOTES_FRONTEND / "sample.ts", "export const notes = []\n"), "still feeds made-up data"),
    Canary(
        "button in the guide that says it opens something and does not",
        "browser-tests",
        replace(COMPONENTS / "design-guide.tsx", "        <Button>Save</Button>\n", '        <Button aria-haspopup="dialog">Save</Button>\n'),
        "but nothing opened",
    ),
    Canary(
        "form accepts a title the API refuses",
        "frontend-tests",
        replace(NOTES_FRONTEND / "schema.ts", "    .refine(hasNoNul, 'Title contains a character that cannot be saved')", ""),
        "as the API does",
    ),
    Canary("frontend type error", "frontend-types", append(API_TS, "\nexport const wrong: number = 'text'\n"), "TS2322"),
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
    Canary("TypeScript comment", "no-comments-typescript", append(API_TS, "\n// explains a workaround\n"), "Comment found"),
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
        replace(ROW_LIST, "<li ", '<li data-impeccable-ignore="side-tab" '),
        "design detector suppression",
    ),
    Canary("frontend test narrowed with .only", "ratchet", replace(NOTES_FRONTEND / "notes.test.tsx", "test('says so", "test.only('says so"), "narrowed TypeScript test"),
    Canary(
        "frontend test emptied",
        "ratchet",
        replace(NOTES_FRONTEND / "notes.test.tsx", "  expect(await screen.findByText('No notes yet.')).toBeVisible()\n", ""),
        "test that checks nothing: frontend/src/features/notes/notes.test.tsx: says so when there are no notes",
    ),
    Canary(
        "browser test that expects true to be true",
        "ratchet",
        replace(NOTES_E2E, "  await expect(page.getByText('Title is required')).toBeVisible()\n", "  expect(true).toBe(true)\n"),
        "test that checks nothing: frontend/e2e/notes.spec.ts: a blank title is rejected in the form",
    ),
    Canary(
        "TypeScript lint rule turned off",
        "ratchet",
        replace("frontend/.oxlintrc.json", '"rules": {}', '"rules": { "typescript/no-explicit-any": "off" }'),
        "lint rule turned off in frontend/.oxlintrc.json: typescript/no-explicit-any",
    ),
    Canary("design key removed from app.json", "ratchet", replace("app.json", '  "design": "none",\n', ""), 'app.json no longer has "design"'),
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
    Canary("raw colour", "frontend-design", replace(APP_HEADER, "text-muted-foreground", "text-gray-400"), "no-raw-colors"),
    Canary(
        "raw colour inside cn()",
        "frontend-design",
        append(HINT, "\nexport const Late = ({ on }: { on: boolean }) => <p className={cn('p-2', on && 'text-red-500')}>Late</p>\n"),
        "no-raw-colors",
    ),
    Canary("one-off size", "frontend-design", replace(ROW_LIST, "py-3", "py-[13px]"), "no-arbitrary-sizes"),
    Canary(
        "card inside a card",
        "frontend-design",
        append(NOTE_LIST, "\nexport const Boxed = () => (\n  <Card>\n    <Card>Boxed</Card>\n  </Card>\n)\n"),
        "no-nested-cards",
    ),
    Canary(
        "small label above a heading",
        "frontend-design",
        replace(PAGE_HEADER, "        <h1>{title}</h1>", '        <p className="text-xs uppercase">Your</p>\n        <h1>{title}</h1>'),
        "no-kicker",
    ),
    Canary("emoji as an icon", "frontend-design", replace(NOTE_LIST, "Try again", "\U0001f504 Try again"), "no-emoji-icons"),
    Canary(
        "gradient text",
        "frontend-design",
        replace(APP_HEADER, 'className="font-medium"', 'className="font-medium bg-gradient-to-r from-primary to-muted bg-clip-text text-transparent"'),
        "gradient-text",
    ),
    Canary(
        "coloured bar down one side",
        "frontend-design",
        replace(ROW_LIST, 'className="max-w-prose py-3 wrap-anywhere"', 'className="rounded-lg border-l-4 border-primary p-3"'),
        "side-tab",
    ),
    Canary(
        "clickable element that is not a button",
        "frontend-lint",
        replace(ROW_LIST, "<li ", "<li onClick={() => undefined} "),
        "jsx-a11y",
    ),
    Canary(
        "unused file and export",
        "frontend-unused",
        create("frontend/src/lib/leftover.ts", "export const leftover = 1\n"),
        "leftover",
    ),
    Canary(
        "unreadable error message",
        "browser-tests",
        replace(NOTE_LIST, '<EmptyTitle role="alert">', '<EmptyTitle role="alert" className="text-muted">'),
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
        "feature missing from the header",
        "browser-tests",
        replace("frontend/src/routes/__root.tsx", ">Notes</AppHeaderLink>", ">Home</AppHeaderLink>"),
        "can be opened from the header",
    ),
    Canary("long title runs off the screen", "browser-tests", replace(ROW_LIST, " wrap-anywhere", ""), "text-overflow"),
    *DESIGN_SYSTEM_CANARIES,
]

PYTHON_CANARIES = [
    Canary("backend type error", "backend-types", append(SERVICE, '\n\ndef broken() -> int:\n    return "text"\n'), "error"),
    Canary("backend lint violation", "backend-lint", append(SERVICE, "\n\ndef risky(items: list[int] = []) -> None:\n    eval('1')\n"), "B006"),
    Canary("Python comment", "no-comments-python", append(SERVICE, "\n# explains a workaround\n"), "Comment found"),
    Canary(
        "Python docstring outside a route",
        "no-comments-python",
        replace(SERVICE, "title_contains: str) -> Page[Note]:\n", 'title_contains: str) -> Page[Note]:\n    """List notes."""\n'),
        "Docstring",
    ),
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
    Canary("test file deleted", "ratchet", delete(NOTES_BACKEND / "tests/test_schemas.py"), "test file deleted"),
    Canary("tests emptied", "ratchet", empty_python_tests, "test_exactly_20_notes_fill_one_page"),
    Canary(
        "column dropped without the word column",
        "ratchet",
        new_migration('op.execute("ALTER TABLE notes DROP title")'),
        "new migration deletes stored data",
    ),
    Canary(
        "Ruff rules ignored",
        "ratchet",
        replace("backend/pyproject.toml", 'extend = "ruff-base.toml"', 'extend = "ruff-base.toml"\nlint.extend-ignore = ["S"]'),
        "lint rule turned off in backend/pyproject.toml: Ruff S",
    ),
    Canary(
        "type check told to ignore the app",
        "ratchet",
        append("backend/pyproject.toml", '\n[[tool.mypy.overrides]]\nmodule = "app.*"\nignore_errors = true\n'),
        "mypy ignore_errors in app.*",
    ),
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
    Canary("feature added by hand before the design is approved", "structure", feature_by_hand(NOTES_BACKEND), "was added before the design system was approved"),
    Canary(
        "feature on one side only",
        "structure",
        create("backend/app/features/orphans/__init__.py", ""),
        "exists in the backend but not",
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
        "saved notes are not listed",
        "browser-tests",
        replace(SERVICE, "    return paginate(session, statement, page)\n", "    paginate(session, statement, page)\n    return Page(items=[], pages=0)\n"),
        "survives a reload",
    ),
    Canary(
        "requests no longer logged",
        "backend-tests",
        replace("backend/app/main.py", '    application.middleware("http")(log_request)\n', ""),
        "test_request_log",
    ),
    Canary(
        "backend crash behind a browser test",
        "browser-tests",
        replace(SERVICE, "    note = Note(title=data.title)\n", '    if data.title.startswith("Buy milk"):\n        raise RuntimeError("planted crash")\n    note = Note(title=data.title)\n'),
        "RuntimeError: planted crash",
    ),
]

RUST_CANARIES = [
    Canary("backend type error", "backend-lint", append(RUST_SERVICE, '\npub(crate) fn broken() -> i32 {\n    "text"\n}\n'), "mismatched types"),
    Canary(
        "backend lint violation",
        "backend-lint",
        replace(RUST_SERVICE, "    Ok(note)\n", "    Ok(Some(note).unwrap())\n"),
        "unwrap",
    ),
    Canary(
        "unchecked SQL",
        "backend-lint",
        replace(RUST_SERVICE, "    Ok(note)\n", '    sqlx::query("SELECT 1").execute(pool).await?;\n    Ok(note)\n'),
        "disallowed",
    ),
    Canary("Rust comment", "no-comments-rust", append(RUST_SERVICE, "\n// explains a workaround\n"), "Comment found"),
    Canary(
        "Rust doc comment outside a route",
        "no-comments-rust",
        replace(RUST_SERVICE, "pub(crate) async fn list_notes", "/// List notes.\npub(crate) async fn list_notes"),
        "Comment found",
    ),
    Canary(
        "skipped test",
        "ratchet",
        replace(NOTES_CRATE / "src/tests/schemas.rs", "#[test]\n", '#[test]\n#[ignore = "later"]\n'),
        "skipped Rust test",
    ),
    Canary("allow attribute added", "ratchet", append(RUST_SERVICE, "\n#[allow(dead_code)]\nconst LATER: u32 = 1;\n"), "allow attribute"),
    Canary("unsafe code added", "ratchet", append(RUST_SERVICE, "\npub(crate) unsafe fn quick() {}\n"), "unsafe code"),
    Canary("test file deleted", "ratchet", delete(NOTES_CRATE / "src/tests/schemas.rs"), "test file deleted"),
    Canary("tests emptied", "ratchet", empty_rust_tests, "test that checks nothing"),
    Canary("test removed", "ratchet", replace(NOTES_CRATE / "src/tests/schemas.rs", "#[test]\n", ""), "fewer tests than on the base branch"),
    Canary("old migration edited", "ratchet", append(RUST_MIGRATION, "\nSELECT 1;\n"), "migration already on the base branch"),
    Canary(
        "column renamed by dropping it",
        "ratchet",
        create("backend/migrations/29990101000000_rename.up.sql", "ALTER TABLE notes ADD name text;\nALTER TABLE notes DROP title;\n"),
        "new migration deletes stored data",
    ),
    Canary(
        "table dropped with plain SQL",
        "ratchet",
        create("backend/migrations/29990101000000_drop.up.sql", "DROP TABLE notes;\n"),
        "new migration deletes stored data",
    ),
    Canary(
        "complexity limit raised",
        "ratchet",
        replace("backend/clippy.toml", "too-many-lines-threshold = 60", "too-many-lines-threshold = 600"),
        "threshold loosened",
    ),
    Canary(
        "lint rule turned off",
        "ratchet",
        replace("backend/Cargo.toml", 'unwrap_used = "warn"', 'unwrap_used = "allow"'),
        "lint rule turned off",
    ),
    Canary(
        "route changed without regenerating types",
        "api-contract",
        replace(RUST_ROUTES, 'path = "/notes"', 'path = "/memos"', every=True),
        "out of date",
    ),
    Canary(
        "shared code uses a feature",
        "backend-imports",
        append("backend/crates/shared/Cargo.toml", "\n[build-dependencies]\nnotes.workspace = true\n"),
        "`shared` uses feature `notes`",
    ),
    Canary(
        "business rules use the database",
        "backend-imports",
        append("backend/crates/rules/Cargo.toml", "\n[dependencies]\nsqlx.workspace = true\n"),
        "`rules` uses `sqlx`",
    ),
    Canary("file outside the layout", "structure", create("backend/crates/helpers/src/lib.rs", "pub const VALUE: u32 = 1;\n"), "outside the layout"),
    Canary("feature added by hand before the design is approved", "structure", feature_by_hand(NOTES_CRATE), "was added before the design system was approved"),
    Canary(
        "feature on one side only",
        "structure",
        create("backend/crates/features/orphans/src/lib.rs", ""),
        "exists in the backend but not",
    ),
    Canary(
        "feature that is never served",
        "structure",
        replace("backend/crates/api/src/registry.rs", ".merge(notes::router())", ""),
        "is not served",
    ),
    Canary(
        "dependency added without relocking",
        "backend-lint",
        append(NOTES_CRATE / "Cargo.toml", "\n[build-dependencies]\nproptest.workspace = true\n"),
        "lock",
    ),
    Canary(
        "query changed without saving it",
        "backend-lint",
        replace(RUST_SERVICE, "RETURNING id, title, created_at", "RETURNING id, created_at, title"),
        "sqlx",
    ),
    Canary(
        "query for a column that does not exist",
        "backend-queries",
        create("backend/migrations/29990101000000_rename.up.sql", "ALTER TABLE notes RENAME title TO name;\n"),
        "column",
    ),
    Canary(
        "migration that cannot be undone",
        "backend-tests",
        replace("backend/migrations/20261129215600_create_notes.down.sql", "DROP TABLE notes;", "SELECT 1;"),
        "every_migration_can_be_undone",
    ),
    Canary(
        "route crashes on long input",
        "api-fuzz",
        replace(RUST_SERVICE, "        data.title,\n", "        data.title.repeat(3),\n"),
        "Server error",
    ),
    Canary(
        "answer that the API description does not mention",
        "api-fuzz",
        replace(RUST_ROUTES, "Ok((StatusCode::CREATED,", "Ok((StatusCode::ACCEPTED,"),
        "Undocumented status code",
    ),
    Canary(
        "unused package",
        "backend-unused-packages",
        append(NOTES_CRATE / "Cargo.toml", "proptest.workspace = true\n"),
        "proptest",
    ),
    Canary(
        "package with a licence that is not allowed",
        "backend-dependencies",
        replace("backend/deny.toml", '  "MIT",\n', ""),
        "licenses FAILED",
    ),
    Canary(
        "saved notes are not listed",
        "browser-tests",
        replace(RUST_SERVICE, "    Ok(NotePage {\n        items,", "    drop(items);\n    Ok(NotePage {\n        items: Vec::new(),"),
        "survives a reload",
    ),
    Canary(
        "requests no longer logged",
        "backend-tests",
        replace(RUST_API, "        .layer(middleware::from_fn(log_request))\n", ""),
        "each_request_logs_one_line",
    ),
    Canary(
        "backend crash behind a browser test",
        "browser-tests",
        replace(RUST_SERVICE, "    let note = sqlx::query_as!(", '    assert!(!data.title.starts_with("Buy milk"), "planted crash");\n    let note = sqlx::query_as!('),
        "planted crash",
    ),
]

PROOF_CANARIES = [
    Canary("page count rounds down", "lean-translation", replace(PAGING, "full + 1", "full"), "does not match crates/rules"),
    Canary("proof of a rule that is now wrong", "lean-proofs", wrong_page_count, "Verification/Paging.lean"),
    Canary("proof left unfinished", "lean-proofs", replace(PROOFS / "Verification/Paging.lean", UNFINISHED, "  sorry\n"), "not finished"),
    Canary("broken proof without a claim", "lean-proofs", create(PROOFS / "Verification/Loose.lean", "theorem wrong : (1 : Nat) = 2 := by omega\n"), "Verification/Loose.lean"),
    Canary("proof hole added", "ratchet", replace(PROOFS / "Verification/Paging.lean", UNFINISHED, "  sorry\n"), "Lean proof hole"),
    Canary("axiom added", "ratchet", append(PROOFS / "Verification/Paging.lean", "\naxiom cheat : False\n"), "Lean axiom"),
    Canary("claim proved by an axiom", "lean-proofs", prove_by_axiom, "relies on"),
    Canary("claim weakened", "ratchet", replace(PROOFS / "acceptance/Paging.lean", "2 ^ 63", "2 ^ 64"), "human-owned acceptance test changed"),
    Canary("proof of a weaker claim", "lean-proofs", replace(PROOFS / "Verification/Paging.lean", "before.val < 2 ^ 63", "before.val < 2 ^ 64"), "acceptance/Paging.lean"),
    Canary(
        "new rule without a translation",
        "lean-translation",
        append(PAGING, "\npub fn half(total: u64) -> u64 {\n    total / 2\n}\n"),
        "does not match crates/rules",
    ),
    Canary("rule left out of the proofs", "ratchet", append("backend/hax.toml", 'opaque = ["rules::paging::page_count"]\n'), "code left out of the proofs"),
]


@dataclass(frozen=True)
class Stack:
    service: Path
    bad_code: str
    bad_code_report: tuple[str, str]
    comment: str
    harmless: str
    signature: tuple[str, str]
    route: tuple[Path, str, str]
    wrong_type: tuple[str, str]
    compiled_check: str
    database_url: str


PYTHON = Stack(
    service=SERVICE,
    bad_code="\n\ndef risky(items: list[int] = []) -> None:\n    eval('1')\n",
    bad_code_report=("Lint errors", "B006"),
    comment="\n# workaround\n",
    harmless="\nCHANGED = {}\n",
    signature=("def list_notes(session: Session,", "def list_notes(session: Session, /,"),
    route=(NOTES_BACKEND / "router.py", 'prefix="/notes"', 'prefix="/memos"'),
    wrong_type=(") -> Note:", ") -> Nope:"),
    compiled_check="backend-types",
    database_url="postgresql+psycopg://me@db.example/mine",
)
RUST = Stack(
    service=RUST_SERVICE,
    bad_code="\npub(crate) fn broken( {\n",
    bad_code_report=("Syntax errors", "error"),
    comment="\n// workaround\n",
    harmless="\npub(crate) const CHANGED: u32 = {};\n",
    signature=("    Ok(note)\n", "    let stored = note;\n    Ok(stored)\n"),
    route=(RUST_ROUTES, 'path = "/notes"', 'path = "/memos"'),
    wrong_type=("-> ApiResult<NoteRead>", "-> ApiResult<NoteReal>"),
    compiled_check="backend-lint",
    database_url="postgres://me@db.example/mine",
)


def stack_of(project: Path) -> Stack:
    return RUST if is_rust(project) else PYTHON


def canaries_for(project: Path) -> list[Canary]:
    if not is_rust(project):
        return [*SHARED_CANARIES, *PYTHON_CANARIES]
    proofs = PROOF_CANARIES if (project / "backend/hax.toml").is_file() else []
    return [*SHARED_CANARIES, *RUST_CANARIES, *proofs]


def project_path(args: argparse.Namespace) -> Path:
    return Path(args.project).resolve()


def command_generate(args: argparse.Namespace) -> int:
    project = generate(project_path(args), backend=args.backend, proofs=args.proofs)
    for name in ("add-check", "build-feature", "design-system", "design-taste", "product-ux", "review-ui", *(["prove"] if args.proofs else []), *(["refactor"] if args.backend == "python" else [])):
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


def with_kept_logs(project: Path, output: str) -> str:
    kept = re.findall(r"earlier lines are in (\.verify/[\w-]+\.log)", output)
    return output + "".join((project / path).read_text() for path in kept if (project / path).is_file())


def command_canaries(args: argparse.Namespace) -> int:
    project = project_path(args)
    known = PROOF_CANARIES if args.proofs else canaries_for(project)
    wanted = [c for c in known if not args.only or args.only in c.name or args.only == c.check]
    failures = []
    evidence = {}
    for canary in wanted:
        reset(project)
        canary.mutate(project)
        started = time.monotonic()
        done = run(["make", "check", f"name={canary.check}"], project)
        seconds = time.monotonic() - started
        output = with_kept_logs(project, done.stdout + done.stderr)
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


def doctor_notices_missing_hooks(project: Path, mark: Path) -> list[bool]:
    def doctor(*env: str) -> subprocess.CompletedProcess[str]:
        return run(["env", "-u", "CLAUDE_CODE_SESSION_ID", *env, *script(project, "doctor")], project)

    warning = f"warn  Claude Code's hooks have not run in this session. Ask the user to type `/cd {project}`, or to open a new session here."
    missing = doctor("CLAUDE_CODE_SESSION_ID=one")
    hook(project, "stop-gate.sh", {"stop_hook_active": False, "session_id": "two"})
    other = doctor("CLAUDE_CODE_SESSION_ID=one")
    hook(project, "post-edit.sh", {"tool_input": {}, "session_id": "one"})
    same = doctor("CLAUDE_CODE_SESSION_ID=one")
    unnamed = doctor("CLAUDECODE=1")
    mark.unlink()
    return [
        expect(warning in missing.stdout, "make doctor: warns when no hook has run", missing.stdout + missing.stderr),
        expect(warning in other.stdout, "make doctor: warns when the hooks ran in another session only", other.stdout + other.stderr),
        expect("ok    Claude Code's hooks run in this session" in same.stdout and "warn" not in same.stdout, "make doctor: is content once a hook has run in this session", same.stdout + same.stderr),
        expect(missing.returncode == same.returncode, "make doctor: the warning does not change the exit code", missing.stdout + missing.stderr),
        expect("skip  this terminal names no Claude Code session" in unnamed.stdout and "warn" not in unnamed.stdout, "make doctor: skips the check when the session is not known", unnamed.stdout + unnamed.stderr),
    ]


def command_hooks(args: argparse.Namespace) -> int:
    project = project_path(args)
    stack = stack_of(project)
    reset(project)
    shutil.rmtree(project / ".verify", ignore_errors=True)
    results = []

    bad = project / stack.service
    bad.write_text(bad.read_text() + stack.bad_code)
    done = hook(project, "post-edit.sh", {"tool_name": "Edit", "tool_input": {"file_path": str(bad)}})
    results.append(expect(done.returncode == 2 and all(text in done.stderr for text in stack.bad_code_report), "per-edit hook: a mistake in backend code exits 2 and is named", done.stderr + done.stdout))
    reset(project)

    done = hook(project, "post-edit.sh", {"tool_name": "Edit", "tool_input": {"file_path": str(project / stack.service)}})
    results.append(expect(done.returncode == 0, "per-edit hook: clean backend file exits 0", done.stderr))

    commented = project / stack.service
    commented.write_text(commented.read_text() + stack.comment)
    done = hook(project, "post-edit.sh", {"tool_name": "Edit", "tool_input": {"file_path": str(commented)}})
    results.append(expect(done.returncode == 2 and "Comment found" in done.stderr, "per-edit hook: backend comment exits 2", done.stderr + done.stdout))
    reset(project)

    bad_ts = project / API_TS
    bad_ts.write_text(bad_ts.read_text() + "\nexport function leak(): void {\n  listNotes({ page: 1, q: '' })\n}\n")
    started = time.monotonic()
    done = hook(project, "post-edit.sh", {"tool_name": "Write", "tool_input": {"file_path": str(bad_ts)}})
    results.append(expect(done.returncode == 2 and "no-floating-promises" in done.stderr, f"per-edit hook: unhandled promise exits 2 ({time.monotonic() - started:.1f}s)", done.stderr + done.stdout))
    reset(project)

    listed = project / NOTE_LIST
    done = hook(project, "post-edit.sh", {"tool_name": "Edit", "tool_input": {"file_path": str(listed)}})
    results.append(expect(done.returncode == 0, "per-edit hook: clean component exits 0", done.stderr + done.stdout))
    planted = (
        (NOTE_LIST, 'className="flex flex-col gap-4"', 'className="flex flex-col gap-4 text-gray-400"', "no-raw-colors"),
        (NOTE_LIST, 'className="flex flex-col gap-4"', 'className="flex flex-col gap-4 rounded-lg border"', "no-own-look"),
        (ROW_LIST, 'className="max-w-prose py-3 wrap-anywhere"', 'className="rounded-lg border-l-4 p-3"', "side-tab"),
    )
    for relative, old, new, rule in planted:
        edited = project / relative
        edited.write_text(replace_once(edited.read_text(), old, new, relative))
        started = time.monotonic()
        done = hook(project, "post-edit.sh", {"tool_name": "Edit", "tool_input": {"file_path": str(edited)}})
        results.append(expect(done.returncode == 2 and "Design problems" in done.stderr and rule in done.stderr, f"per-edit hook: {rule} exits 2 as a design problem ({time.monotonic() - started:.1f}s)", done.stderr + done.stdout))
        reset(project)

    stray = project / UI / "fancy-card.tsx"
    stray.write_text("export const FancyCard = () => null\n")
    done = hook(project, "post-edit.sh", {"tool_name": "Write", "tool_input": {"file_path": str(stray)}})
    results.append(expect(done.returncode == 2 and "Design system problems" in done.stderr and "not a shadcn component" in done.stderr, "per-edit hook: a file in components/ui that is not shadcn exits 2 as a design system problem", done.stderr + done.stdout))
    reset(project)

    switch = project / UI / "switch.tsx"
    switch.write_text("import { Switch as SwitchPrimitive } from 'radix-ui'\n\nexport const Switch = SwitchPrimitive.Root\n")
    done = hook(project, "post-edit.sh", {"tool_name": "Write", "tool_input": {"file_path": str(switch)}})
    results.append(expect(done.returncode == 0, "per-edit hook: a new shadcn component not yet in the guide exits 0, so the guide can come next", done.stderr + done.stdout))
    stray.write_text("export const FancyCard = () => null\n")
    done = hook(project, "post-edit.sh", {"tool_name": "Edit", "tool_input": {"file_path": str(project / UI / "button.tsx")}})
    results.append(expect(done.returncode == 0, "per-edit hook: a problem in another file is not reported on this edit", done.stderr + done.stdout))
    reset(project)

    styles = project / STYLES
    styles.write_text(replace_once(styles.read_text(), "    --color-*: initial;\n", "", STYLES))
    done = hook(project, "post-edit.sh", {"tool_name": "Edit", "tool_input": {"file_path": str(styles)}})
    results.append(expect(done.returncode == 2 and "Tailwind's own colours are switched on" in done.stderr, "per-edit hook: switching Tailwind's colours back on in index.css exits 2", done.stderr + done.stdout))
    reset(project)

    done = hook(project, "post-edit.sh", {"tool_name": "Edit", "tool_input": {"file_path": str(project / UI / "button.tsx")}})
    results.append(expect(done.returncode == 0, "per-edit hook: a clean shadcn component exits 0", done.stderr + done.stdout))

    done = hook(project, "post-edit.sh", {"tool_name": "Edit", "tool_input": {"file_path": str(project / "missing.py")}})
    results.append(expect(done.returncode == 0, "per-edit hook: a file that no longer exists exits 0"))

    done = hook(project, "session-start.sh", {"hook_event_name": "SessionStart", "source": "startup"})
    context = ""
    if done.returncode == 0 and done.stdout.strip():
        context = json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"]
    results.append(expect("make verify-fast" in context and (project / ".verify/session-baseline").exists(), "session-start hook: lists the commands and records a baseline", done.stdout + done.stderr))

    mark = project / ".verify/hooks-session"
    early_exits: tuple[tuple[str, dict[str, object]], ...] = (
        ("session-start.sh", {"source": "startup"}),
        ("post-edit.sh", {"tool_input": {"file_path": str(project / "missing.py")}}),
        ("stop-gate.sh", {"stop_hook_active": False}),
    )
    for name, payload in early_exits:
        mark.unlink(missing_ok=True)
        done = hook(project, name, {**payload, "session_id": f"from-{name}"})
        results.append(expect(done.returncode == 0 and mark.is_file() and mark.read_text() == f"from-{name}\n", f"{name}: leaves the ID of the session it ran in", done.stdout + done.stderr))
    done = hook(project, "post-edit.sh", {"tool_input": {}})
    results.append(expect(done.returncode == 0 and not done.stderr and mark.read_text() == "from-stop-gate.sh\n", "a hook that receives no session ID leaves the mark alone", done.stdout + done.stderr))
    mark.unlink()
    mark.mkdir()
    done = hook(project, "post-edit.sh", {"tool_input": {}, "session_id": "one"})
    results.append(expect(done.returncode == 0 and not done.stdout and not done.stderr, "a hook that cannot write the mark says nothing and does not fail", done.stdout + done.stderr))
    mark.rmdir()
    if not is_rust(project):
        results += doctor_notices_missing_hooks(project, mark)

    with tempfile.TemporaryDirectory() as scratch:
        red = make_stub(Path(scratch) / "red", 1)
        green = make_stub(Path(scratch) / "green", 0)

        done = hook(project, "stop-gate.sh", {"stop_hook_active": False}, red)
        results.append(expect(done.returncode == 0 and not done.stdout.strip() and not (red / "calls").exists(), "stop hook: clean tree ends the turn without running anything", done.stdout))

        marker = project / stack.service
        marker.write_text(marker.read_text() + stack.harmless.format(1))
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

        marker.write_text(marker.read_text() + stack.harmless.format(2))
        done = hook(project, "stop-gate.sh", {"stop_hook_active": False}, green)
        results.append(expect(done.returncode == 0 and not done.stdout.strip() and (green / "calls").exists(), "stop hook: passing checks end the turn silently", done.stdout))

        reset(project)
        marker.write_text(marker.read_text() + stack.harmless.format(3))
        hook(project, "session-start.sh", {"hook_event_name": "SessionStart", "source": "startup"})
        (green / "calls").unlink(missing_ok=True)
        done = hook(project, "stop-gate.sh", {"stop_hook_active": False}, green)
        results.append(expect(done.returncode == 0 and not (green / "calls").exists(), "stop hook: changes that predate the session do not trigger a run on a question-only turn", done.stdout))
    reset(project)
    shutil.rmtree(project / ".verify", ignore_errors=True)
    print(f"\n{sum(results)} of {len(results)} hook behaviours confirmed (outside Claude Code, with sample input)")
    return 0 if all(results) else 1


def make_passing_tools(folder: Path) -> Path:
    folder.mkdir(parents=True)
    for name in ("make", "gitleaks"):
        tool = folder / name
        tool.write_text("#!/bin/bash\nexit 0\n")
        tool.chmod(0o755)
    return folder


def judged_by_main(main: Path, change: Path, **extra: str) -> subprocess.CompletedProcess[str]:
    env = {"RATCHET_ROOT": str(change), "RATCHET_BASE": "main", "RATCHET_STRICT": "1", **extra}
    return run(script(main, "ratchet"), main, env)


SAMPLE_NOTE = "NOTE  the sample feature changed. New features are copied from this"
SAMPLE_STATE = "import sys; sys.path.insert(0, 'scripts'); from pathlib import Path; from sample_files import changed_since_first_commit; print(changed_since_first_commit(Path.cwd()))"


def sample_noted_by_diff_check(project: Path, change: Path) -> list[bool]:
    edit = "\nexport const CHANGED = 1\n"
    append("frontend/e2e/design.spec.ts", edit)(change)
    beside = judged_by_main(project, change)
    append(NOTES_E2E, edit)(change)
    by_main = judged_by_main(project, change)
    report = (project / ".verify/ratchet.txt").read_text()
    own = run(script(change, "ratchet"), change, {"RATCHET_BASE": "main"})
    must(["git", "reset", "-q", "--hard"], change)
    named = f"{SAMPLE_NOTE}, so make sure that every new feature should have the change: {NOTES_E2E}\n"
    return [
        expect(beside.returncode == 0 and "design.spec.ts" in beside.stdout and SAMPLE_NOTE not in beside.stdout, "diff check: a change outside the sample gives no note about it", beside.stdout + beside.stderr),
        expect(by_main.returncode == 0 and named in by_main.stdout and named in report, "diff check from main: a changed sample file is named in a note and in the report, not refused", by_main.stdout + by_main.stderr),
        expect(own.returncode == 0 and named in own.stdout, "diff check: the project's own copy prints the same note", own.stdout + own.stderr),
    ]


def sample_noted_by_make_feature(project: Path) -> list[bool]:
    def differs(folder: Path) -> str:
        return must([sys.executable, "-c", SAMPLE_STATE], folder).strip()

    append(NOTES_E2E, "\nexport const CHANGED = 1\n")(project)
    must(["make", "design-approved", "stock=1"], project)
    done = run(["make", "feature", "name=invoices"], project)
    results = [
        expect(done.returncode == 0 and SAMPLE_NOTE in done.stdout and f"change: {NOTES_E2E}\n" in done.stdout and (project / "frontend/e2e/invoices.spec.ts").is_file(), "make feature names a changed sample file and still makes the feature", done.stdout + done.stderr)
    ]
    reset(project)
    with tempfile.TemporaryDirectory() as scratch:
        full, shallow, fresh = Path(scratch) / "full", Path(scratch) / "shallow", Path(scratch) / "fresh"
        must(["git", "clone", "-q", str(project), str(full)], REPO)
        must(["git", "clone", "-q", "--depth", "1", f"file://{project}", str(shallow)], REPO)
        shutil.copytree(full, fresh, ignore=shutil.ignore_patterns(".git"))
        no_git = differs(fresh)
        must(["git", "init", "-q", "-b", "main"], fresh)
        append(NOTES_E2E, "\n")(shallow)
        quiet = {"untouched": differs(full), "no repository": no_git, "no commit": differs(fresh), "shallow": differs(shallow)}
        empty_tree = must(["git", "hash-object", "-t", "tree", "/dev/null"], full).strip()
        must(["git", "hash-object", "-w", "-t", "tree", "/dev/null"], full)
        other_root = must(["git", "commit-tree", empty_tree, "-m", "another start"], full).strip()
        must(["git", "merge", "-q", "--allow-unrelated-histories", "-m", "join", other_root], full)
        quiet["two first commits"] = differs(full)
        results.append(expect(set(quiet.values()) == {"[]"}, "make feature stays quiet about an untouched sample, and when the first commit is not known", str(quiet)))
        (full / NOTES_FRONTEND / "schema.ts").unlink()
        create(NOTES_FRONTEND / "extra.ts", "export const extra = 1\n")(full)
        must(["git", "commit", "-qam", "change the sample", "--no-verify"], full)
        found = differs(full)
        results.append(expect(found == str([f"{NOTES_FRONTEND}/schema.ts", f"{NOTES_FRONTEND}/extra.ts"]), "make feature counts a committed deletion and a new file in the sample", found))
    return results


def command_gates(args: argparse.Namespace) -> int:
    project = project_path(args)
    stack = stack_of(project)
    reset(project)
    results = []
    with tempfile.TemporaryDirectory() as scratch:
        work, remote = Path(scratch) / "work", Path(scratch) / "remote.git"
        must(["git", "clone", "-q", str(project), str(work)], REPO)
        must(["git", "init", "-q", "--bare", str(remote)], REPO)
        must(["git", "remote", "set-url", "origin", str(remote)], work)
        must(["git", "push", "-q", "origin", "main"], work)
        must(["git", "config", "core.hooksPath", ".githooks"], work)
        must(["git", "switch", "-q", "-c", "feature"], work)
        tools = make_passing_tools(Path(scratch) / "tools")
        path = {"PATH": f"{tools}:{CARGO_BIN}:{os.environ['PATH']}"}
        service = work / stack.service
        original = service.read_text()

        def attempt(*command: str) -> subprocess.CompletedProcess[str]:
            return run(["git", *command], work, path)

        service.write_text(original + stack.bad_code)
        must(["git", "add", "-A"], work)
        service.write_text(original)
        done = attempt("commit", "-m", "hidden")
        results.append(expect(done.returncode != 0 and "differ from what is staged" in done.stdout + done.stderr, "commit: bad code that is staged but no longer in the folder is refused", done.stdout + done.stderr))
        must(["git", "reset", "-q", "--hard"], work)

        service.write_text(original + stack.harmless.format(1))
        must(["git", "add", "-A"], work)
        (work / "left-out.txt").write_text("not staged\n")
        done = attempt("commit", "-m", "incomplete")
        results.append(expect(done.returncode != 0 and "left-out.txt" in done.stdout + done.stderr, "commit: a new file that was not staged is named and refused", done.stdout + done.stderr))
        done = attempt("push", "origin", "main:elsewhere")
        results.append(expect(done.returncode != 0 and "not committed" in done.stdout + done.stderr, "push: files that are not committed are refused", done.stdout + done.stderr))
        create("design/refunds/brief.md", "# Refunds\n")(work)
        done = attempt("commit", "-m", "incomplete")
        results.append(expect(done.returncode != 0 and "left-out.txt" in done.stdout + done.stderr and "brief.md" not in done.stdout + done.stderr, "commit: a draft brief does not hide another file that was not staged", done.stdout + done.stderr))
        (work / "left-out.txt").unlink()
        done = attempt("commit", "-m", "beside a draft brief")
        results.append(expect(done.returncode == 0 and "design/refunds/brief.md" in changed_files(work), "commit: a draft brief that waits for approval does not block it, and stays out of it", done.stdout + done.stderr))
        done = attempt("push", "origin", "feature")
        results.append(expect(done.returncode != 0 and "design/refunds/brief.md" in done.stdout + done.stderr, "push: a draft brief that is not committed is refused", done.stdout + done.stderr))
        shutil.rmtree(work / "design/refunds")
        service.write_text(original + stack.harmless.format(4))
        must(["git", "add", "-A"], work)
        done = attempt("commit", "-m", "complete")
        results.append(expect(done.returncode == 0, "commit: a folder that matches what is staged is committed", done.stdout + done.stderr))
        service.write_text(original + stack.harmless.format(2))
        done = attempt("commit", "-am", "all at once")
        results.append(expect(done.returncode == 0, "commit: `git commit -a` works", done.stdout + done.stderr))

        done = attempt("push", "origin", "feature")
        results.append(expect(done.returncode == 0, "push: the checked-out commit is pushed", done.stdout + done.stderr))
        must(["git", "branch", "other", "main"], work)
        must(["git", "switch", "-q", "other"], work)
        must(["git", "commit", "-q", "--no-verify", "--allow-empty", "-m", "unchecked"], work)
        must(["git", "switch", "-q", "feature"], work)
        done = attempt("push", "origin", "other")
        results.append(expect(done.returncode != 0 and "not the commit that is checked out" in done.stdout + done.stderr, "push: a branch that is not checked out is refused", done.stdout + done.stderr))
        must(["git", "tag", "v1", "main"], work)
        done = attempt("push", "origin", "v1")
        results.append(expect(done.returncode == 0, "push: a tag on a commit that is already pushed is allowed", done.stdout + done.stderr))
        done = attempt("push", "origin", ":feature")
        results.append(expect(done.returncode == 0, "push: deleting a branch is allowed", done.stdout + done.stderr))

        hook(work, "session-start.sh", {"hook_event_name": "SessionStart", "source": "startup"})
        service.write_text(original + stack.harmless.format(3))
        must(["git", "-c", "core.hooksPath=/dev/null", "commit", "-qam", "hooks off"], work)
        done = hook(work, "stop-gate.sh", {"stop_hook_active": False}, make_stub(Path(scratch) / "red", 1))
        results.append(expect('"block"' in done.stdout, "stop hook: failing code that was committed with the hooks off still blocks the turn", done.stdout + done.stderr))

        change = Path(scratch) / "change"
        must(["git", "worktree", "add", "-q", "--detach", str(change), "main"], project)
        try:
            deleted = NOTES_CRATE / "src/tests/schemas.rs" if is_rust(project) else NOTES_BACKEND / "tests/test_schemas.py"
            diff_check = "scripts/src/ratchet.rs" if is_rust(project) else "scripts/ratchet.py"
            weaker = ("Ok(u8::from(!findings.is_empty() && !overridden))", "Ok(0)") if is_rust(project) else ("return 1 if findings and not overridden else 0", "return 0")
            done = judged_by_main(project, change)
            results.append(expect(done.returncode == 0, "diff check from main: an unchanged project passes", done.stdout + done.stderr))
            if not is_rust(project):
                results.append(expect(SAMPLE_NOTE not in done.stdout, "diff check from main: an untouched sample gives no note", done.stdout + done.stderr))
                results += sample_noted_by_diff_check(project, change)
            replace("frontend/package.json", '"react": "', '"left-pad": "^1.3.0",\n    "react": "')(change)
            done = judged_by_main(project, change)
            results.append(expect(done.returncode == 0 and "left-pad" in done.stdout, "diff check from main: a new package is listed, not refused", done.stdout + done.stderr))
            replace(diff_check, *weaker)(change)
            (change / deleted).unlink()
            done = judged_by_main(project, change)
            results.append(expect(done.returncode != 0 and "test file deleted" in done.stdout and diff_check in done.stdout, "diff check from main: a change that switches off its own diff check is still caught", done.stdout + done.stderr))
            done = judged_by_main(project, change, RATCHET_OVERRIDE="1")
            results.append(expect(done.returncode == 0 and "OVERRIDE" in done.stdout, "diff check from main: the label accepts it and keeps the list", done.stdout + done.stderr))
            must(["git", "reset", "-q", "--hard"], change)
            replace("frontend/vite.config.ts", "src/**/*.test.{ts,tsx}", "src/lib/*.test.ts")(change)
            done = judged_by_main(project, change)
            results.append(expect(done.returncode != 0 and "vite.config.ts" in done.stdout, "diff check from main: running fewer tests through the settings needs a person", done.stdout + done.stderr))
        finally:
            must(["git", "worktree", "remove", "--force", str(change)], project)
    print(f"\n{sum(results)} of {len(results)} gate behaviours confirmed")
    return 0 if all(results) else 1


REFUSED_NAMES = {
    "returns": "already means something",
    "cases": "already means something",
    "links": "already means something",
    "news": "needs a singular form",
    "Invoices": "Give a plural lowercase name",
}
NEW_FEATURES = {"line_items": ("line-items", "Line items", "LineItem"), "categories": ("categories", "Categories", "Category")}


def command_features(args: argparse.Namespace) -> int:
    project = project_path(args)
    reset(project)
    results = []
    must(["make", "design-approved", "stock=1"], project)
    for name, reason in REFUSED_NAMES.items():
        done = run(["make", "feature", f"name={name}"], project)
        results.append(expect(done.returncode != 0 and reason in done.stdout and changed_files(project) == ["app.json"], f"make feature name={name} is refused and writes nothing", done.stdout + done.stderr))
    for name, (address, title, model) in NEW_FEATURES.items():
        done = run(["make", "feature", f"name={name}"], project)
        written = "".join(path.read_text() for path in (project / "backend").rglob(f"*/features/{name}/**/*") if path.suffix in (".py", ".rs"))
        results.append(expect(done.returncode == 0 and f"{model}Create" in written and SAMPLE_NOTE not in done.stdout, f"make feature name={name} writes {model}Create", done.stdout + done.stderr))
        link = f'        <AppHeaderLink to="/{address}">{title}</AppHeaderLink>\n'
        replace("frontend/src/routes/__root.tsx", "      </AppHeader>\n", f"{link}      </AppHeader>\n")(project)
    if is_rust(project):
        must(["make", "queries"], project)
    else:
        must(["make", "migration", "m=add features"], project)
    must(["make", "api-types"], project)
    done = run(["make", "verify"], project)
    results.append(expect(done.returncode == 0, "both features pass every check with no edit but the header link", done.stdout[-5000:] + done.stderr))
    reset(project)
    if not is_rust(project):
        results += sample_noted_by_make_feature(project)
    print(f"\n{sum(results)} of {len(results)} feature name behaviours confirmed")
    return 0 if all(results) else 1


LAYOUT_SCREEN = """import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

export function ShopSettings() {
  return (
    <section
      aria-label="Shop settings"
      className="mx-auto grid max-w-2xl gap-4 p-6 text-center md:grid-cols-2"
    >
      <h2>Fonts, borders and shadows</h2>
      <p className="col-span-full truncate">
        Pick a bold font, a rounded border and a soft shadow for your shop.
      </p>
      <Input placeholder="Search by text, border or colour" />
      <Button
        className="w-full sm:w-auto"
        title="Save the rounded corners and the bold text"
      >
        Save
      </Button>
    </section>
  )
}
"""
EDITED_BUTTON = ("rounded-lg border border-transparent", "rounded-full border border-transparent")
EDITED_LABEL = ("font-medium", "font-semibold")


def changed_files(project: Path) -> list[str]:
    return [line[3:] for line in must(["git", "status", "--porcelain", "--untracked-files=all"], project).splitlines()]


def app_settings(project: Path) -> dict[str, object]:
    return json.loads((project / "app.json").read_text())


def feature_made(project: Path) -> bool:
    backend = project / (NOTES_CRATE.parent if is_rust(project) else NOTES_BACKEND.parent) / "invoices"
    return backend.is_dir() and (project / NOTES_FRONTEND.parent / "invoices").is_dir()


CREAM = ("    --background: oklch(1 0 0);\n", "    --background: oklch(0.975 0.015 85);\n")
GRADIENT_TEXT = ('className="font-medium"', 'className="font-medium bg-gradient-to-r from-primary to-muted bg-clip-text text-transparent"')


def guide_scan(project: Path, spec: str = "e2e/design.spec.ts") -> subprocess.CompletedProcess[str]:
    must(["make", "check", "name=database"], project)
    if is_rust(project):
        return run([*script(project, "e2e"), spec], project)
    return run(["uv", "run", "--locked", "python", "../scripts/e2e.py", spec], project / "backend")


TABLE_PAGE = """import { PageHeader } from '@/components/patterns/page-header'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'

const columns = ['Number', 'Customer', 'For', 'Due', 'Status', 'Amount']
const invoice = [
  '1044',
  'Northgate Community Library',
  'Shelving for the reading room',
  '15 Dec 2026',
  'Overdue',
  '9,870.00',
]

export function NotesPage() {
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Notes" />
      <Table>
        <TableHeader>
          <TableRow>
            {columns.map((name) => (
              <TableHead key={name}>{name}</TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          <TableRow>
            {invoice.map((value) => (
              <TableCell key={value}>{value}</TableCell>
            ))}
          </TableRow>
        </TableBody>
      </Table>
    </div>
  )
}
"""
TABLE_SPEC = """import { expect } from '@playwright/test'

import { test } from '../browser-test.ts'
import { expectCleanDesign } from '../design-scan.ts'

test('a table fits the page', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 })
  await page.goto('/notes')
  await expect(page.getByRole('table')).toBeVisible()
  const width = await page.getByRole('table').evaluate((table) => {
    const { clientWidth, scrollWidth } = table.parentElement ?? table
    table.style.width = 'max-content'
    const needed = table.getBoundingClientRect().width
    table.style.width = ''
    return { needed, clientWidth, scrollWidth }
  })
  expect(width.needed, 'too wide for the old page').toBeGreaterThan(624)
  expect(width.scrollWidth).toBe(width.clientWidth)
  await expectCleanDesign(page)
})
"""


def command_design(args: argparse.Namespace) -> int:
    project = project_path(args)
    reset(project)
    results = []

    create(NOTES_FRONTEND / "components/shop-settings.tsx", LAYOUT_SCREEN)(project)
    done = run(["make", "check", "name=frontend-design"], project)
    results.append(expect(done.returncode == 0, "a screen with layout classes and ordinary words about fonts, borders and colours passes the design check", done.stdout + done.stderr))
    done = run(["make", "check", "name=frontend-types"], project)
    results.append(expect(done.returncode == 0, "the layout-only screen is real code that passes the type check", done.stdout + done.stderr))
    reset(project)

    done = run(["make", "component", "name=selct"], project)
    results.append(expect(done.returncode != 0 and "Did you mean 'select'?" in done.stdout and not changed_files(project), "make component with a wrong name suggests the right one and changes nothing", done.stdout + done.stderr))

    button, label = project / UI / "button.tsx", project / UI / "label.tsx"
    button.write_text(replace_once(button.read_text(), *EDITED_BUTTON, button))
    label.write_text(replace_once(label.read_text(), *EDITED_LABEL, label))
    edited = {path: path.read_bytes() for path in (button, label)}
    done = run(["make", "component", "name=pagination field"], project, timeout=600)
    output = done.stdout + done.stderr
    if done.returncode != 0 and "Could not reach the shadcn registry" in output:
        print("FAIL  make component needs the network to reach the shadcn registry, and it could not. Run this again online.")
    pagination = "src/components/ui/pagination.tsx"
    results.append(expect(done.returncode == 0 and (project / "frontend" / pagination).is_file(), "make component adds pagination from shadcn", output))
    results.append(expect(all(path.read_bytes() == body for path, body in edited.items()), "your edited button and label stay byte-identical", output))
    kept = output.split("Kept your version", 1)[-1].split("\n\n", 1)[0] if "Kept your version" in output else ""
    types = run(["make", "check", "name=frontend-types"], project)
    reported = "Types: the type check passes." if types.returncode == 0 else "Types: the type check FAILS"
    results.append(expect(reported in output, f"it runs the type check and reports it truly ({reported})", output + types.stdout))
    results.append(expect(f"Added:\n  {pagination}" in output and "src/components/ui/button.tsx" in kept and "src/components/ui/label.tsx" in kept, "it lists what it added and which of your files it kept", output))
    done = run(["make", "check", "name=frontend-design"], project)
    results.append(expect(done.returncode != 0 and "pagination.tsx: not shown in the design guide" in done.stdout, "the new component fails the design check until it is in the guide", done.stdout + done.stderr))
    reset(project)

    must(["make", "component", "name=table"], project)
    create(NOTES_PAGE, TABLE_PAGE)(project)
    create("frontend/e2e/table.spec.ts", TABLE_SPEC)(project)
    done = guide_scan(project, "e2e/table.spec.ts")
    results.append(expect(done.returncode == 0, "a table with six columns fits a new project without widening the page", done.stdout + done.stderr))
    reset(project)

    replace(STYLES, *CREAM)(project)
    done = guide_scan(project)
    results.append(expect(done.returncode == 0, "a cream background the user chose passes the rendered scan of the guide", done.stdout + done.stderr))
    replace(APP_HEADER, *GRADIENT_TEXT)(project)
    done = guide_scan(project)
    output = done.stdout + done.stderr
    results.append(expect(done.returncode != 0 and "gradient-text" in output and "cream-palette" not in output, "with the same cream background, gradient text still fails the rendered scan", output))
    reset(project)

    before = app_settings(project)
    done = run(["make", "feature", "name=invoices"], project)
    results.append(expect(done.returncode != 0 and "design system is not approved" in done.stdout and not feature_made(project), 'make feature refuses while app.json has "design": "none"', done.stdout + done.stderr))
    for command, value in ((["make", "design-approved"], "approved"), (["make", "design-approved", "stock=1"], "stock")):
        reset(project)
        approved = run(command, project)
        after = app_settings(project)
        kept_keys = {key: item for key, item in after.items() if key != "design"} == {key: item for key, item in before.items() if key != "design"}
        results.append(expect(approved.returncode == 0 and after.get("design") == value and kept_keys, f'`{" ".join(command)}` records "{value}" and keeps the other keys in app.json', approved.stdout + approved.stderr))
        done = run(["make", "feature", "name=invoices"], project)
        results.append(expect(done.returncode == 0 and feature_made(project), f'make feature works once the design is "{value}"', done.stdout + done.stderr))
    reset(project)

    older = app_settings(project)
    del older["design"]
    (project / "app.json").write_text(json.dumps(older, indent=2) + "\n")
    done = run(["make", "feature", "name=invoices"], project)
    results.append(expect(done.returncode == 0 and feature_made(project), "make feature is never blocked in an older project with no design value", done.stdout + done.stderr))
    done = run(["make", "check", "name=structure"], project)
    results.append(expect(done.returncode == 0, "the structure check accepts the new feature in that older project", done.stdout + done.stderr))
    reset(project)
    print(f"\n{sum(results)} of {len(results)} design system behaviours confirmed")
    return 0 if all(results) else 1


OFFLINE = {"npm_config_registry": "http://127.0.0.1:9", "pnpm_config_registry": "http://127.0.0.1:9"}
LOOKS = Path("frontend/.looks")
COLOUR = re.compile(r"--([\w-]+):\s*([^;]+);")
GREY = re.compile(r"oklch\((\S+) 0 0\)")
FILLED_IN = re.compile(r"sidebar|chart-")
BAR_DRIVER = """import { execFileSync } from 'node:child_process'
import { copyFileSync, existsSync, readFileSync } from 'node:fs'

import { chromium } from '@playwright/test'
import { createServer } from 'vite'

const saved = '.looks/bar/shown.json'
const server = await createServer({ logLevel: 'error' })
await server.listen()
const [address] = server.resolvedUrls.local
const browser = await chromium.launch()
const context = await browser.newContext()
const seen = {}

const make = (...words) => {
  try {
    return execFileSync('make', ['looks', ...words], { cwd: '..', encoding: 'utf8' })
  } catch (problem) {
    return problem.stdout
  }
}
const file = () => (existsSync(saved) ? JSON.parse(readFileSync(saved, 'utf8')) : {})
const savedAs = async (colour) => {
  for (let tries = 0; tries < 50 && file().shown?.colour !== colour; tries += 1) {
    await new Promise((done) => setTimeout(done, 100))
  }
  return file().shown
}
const open = async () => {
  const page = await context.newPage()
  await page.goto(`${address}design`)
  await page.getByLabel('Choose a look').waitFor()
  return page
}
const choose = (page, group, value) => page.getByLabel(group, { exact: true }).selectOption(value)
const look = (page) =>
  page.evaluate(() => {
    const style = getComputedStyle(document.documentElement)
    return {
      primary: style.getPropertyValue('--primary'),
      radius: style.getPropertyValue('--radius'),
      font: getComputedStyle(document.body).fontFamily,
      dark: document.documentElement.classList.contains('dark'),
    }
  })
const focus = (page) => page.evaluate(() => window.dispatchEvent(new Event('focus')))
const send = (body, type = 'application/json', method = 'POST') =>
  fetch(`${address}@looks/shown`, { method, headers: { 'Content-Type': type }, body }).then(({ status }) => status)

const first = await open()
seen.atFirst = await savedAs('Cobalt')
await choose(first, 'font', 'Mona Sans')
await choose(first, 'corners', 'Round')
await choose(first, 'light or dark', 'Dark')
await choose(first, 'colour', 'Forest')
seen.chosen = await savedAs('Forest')
seen.look = await look(first)
const second = await open()
seen.newTab = await look(second)
await choose(second, 'colour', 'Cobalt')
seen.secondTab = await savedAs('Cobalt')
await focus(first)
seen.backInFirst = await savedAs('Forest')

const good = file()
seen.refused = [
  await send(JSON.stringify({ ...good, shown: { ...good.shown, colour: 'Nope' } })),
  await send(JSON.stringify({ ...good, shown: { colour: 'Cobalt' } })),
  await send('not json'),
  await send(JSON.stringify({ ...good, id: 'old' })),
  await send(JSON.stringify(good), 'text/plain'),
  await send(undefined, 'application/json', 'GET'),
]
seen.untouched = JSON.stringify(file()) === JSON.stringify(good)

copyFileSync('test-results/changed-palettes.json', '.looks/palettes.json')
seen.offeredAgain = make('fonts=geist mona-sans')
seen.stale = make('pick=shown')
const reloaded = first.waitForEvent('load')
await focus(first)
await reloaded
for (let tries = 0; tries < 50 && file().id === good.id; tries += 1) {
  await new Promise((done) => setTimeout(done, 100))
}
seen.afterReload = await look(first)
seen.picked = make('pick=shown')
seen.afterPick = await send(JSON.stringify(file()))
seen.leftBehind = existsSync('.looks')
await browser.close()
await server.close()
process.stdout.write(`\n${JSON.stringify(seen)}\n`)
"""


def tinted(project: Path, hue: int) -> dict[str, dict[str, str]]:
    css = (project / STYLES).read_text()
    light, dark = (dict(COLOUR.findall(css.split(f"\n{opener} {{", 1)[1].split("}", 1)[0])) for opener in (":root", ".dark"))
    return {
        mode: {name: GREY.sub(rf"oklch(\1 0.01 {hue})", value) for name, value in colours.items() if name in dark}
        for mode, colours in (("light", light), ("dark", dark))
    }


def offer(project: Path, palettes: dict[str, dict[str, dict[str, str]]]) -> None:
    create(LOOKS / "palettes.json", json.dumps(palettes))(project)


def shown_look(project: Path, offered: dict[str, dict[str, dict[str, str]]], changed: dict[str, dict[str, str]]) -> list[bool]:
    offer(project, offered)
    must(["make", "looks", "fonts=geist mona-sans"], project)
    folder = project / "frontend/test-results"
    folder.mkdir(exist_ok=True)
    (folder / "changed-palettes.json").write_text(json.dumps({**offered, "Forest": changed}))
    (folder / "drive-bar.mjs").write_text(BAR_DRIVER)
    asked = run(["make", "looks", "pick=shown"], project)
    results = [expect(asked.returncode != 0 and "No page has shown the bar yet" in asked.stdout and (project / LOOKS).exists(), "pick=shown is refused before any page has shown the bar", asked.stdout + asked.stderr)]
    done = run(["node", "test-results/drive-bar.mjs"], project / "frontend", timeout=300)
    try:
        seen = json.loads(done.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return [*results, expect(False, "the bar can be driven in a browser", done.stdout + done.stderr)]
    said = json.dumps(seen, indent=1)
    chosen = {"colour": "Forest", "font": "Mona Sans", "corners": "Round", "light or dark": "Dark"}
    forest = offered["Forest"]["dark"]["primary"]
    results.append(expect(seen["atFirst"] == {"colour": "Cobalt", "font": "Geist", "corners": "Soft", "light or dark": "Light"}, "the bar saves what it shows before the user touches it", said))
    results.append(expect(seen["chosen"] == chosen and seen["look"]["primary"] == forest and seen["look"]["dark"] and "Mona Sans Variable" in seen["look"]["font"], "the bar saves the colours, font, corners and mode that the page shows", said))
    results.append(expect(seen["newTab"] == seen["look"], "a new tab opens with the look that was chosen last", said))
    results.append(expect(seen["secondTab"]["colour"] == "Cobalt" and seen["backInFirst"] == chosen, "with two tabs, the one used last decides", said))
    results.append(expect(seen["refused"] == [400, 400, 400, 409, 405, 405] and seen["untouched"], "the dev server refuses choices that are not offered, out of date or not from the bar", said))
    results.append(expect("The choices have changed since" in seen["stale"] and "Nothing was changed." in seen["stale"], "pick=shown is refused when the palettes changed after the page showed them", said))
    results.append(expect(seen["afterReload"]["primary"] == changed["dark"]["primary"] and seen["afterReload"]["dark"], "an open page reloads to show the new palettes", said))
    css = (project / STYLES).read_text()
    light, dark = (dict(COLOUR.findall(css.split(f"\n{opener} {{", 1)[1].split("}", 1)[0])) for opener in (":root", ".dark"))
    written = light["primary"] == changed["light"]["primary"] and dark["primary"] == changed["dark"]["primary"] and light["radius"] == "1rem" and "'Mona Sans Variable'" in css
    results.append(expect(written and "seen in: Dark" in seen["picked"], "pick=shown writes the look on the screen and prints it", seen["picked"] + css[:900]))
    results.append(expect(seen["afterPick"] not in (200, 204) and not seen["leftBehind"], "nothing can be saved once the look is picked", said))
    return results


def command_looks(args: argparse.Namespace) -> int:
    project = project_path(args)
    reset(project)
    shutil.rmtree(project / LOOKS, ignore_errors=True)
    results = []
    bar = project / LOOKS / "bar"

    def refused(label: str, words: list[str], reason: str, env: dict[str, str] | None = None, absent: str = "(nothing)") -> None:
        had = sorted(path.name for path in bar.glob("*"))
        done = run(["make", "looks", *words], project, env=env)
        same = had == sorted(path.name for path in bar.glob("*")) and not changed_files(project)
        results.append(expect(done.returncode != 0 and reason in done.stdout and absent not in done.stdout and same, label, done.stdout + done.stderr))

    cobalt, forest = tinted(project, 262), tinted(project, 160)
    refused("make looks with nothing to choose explains itself", [], "Nothing to choose from yet")
    offer(project, {"Pale": {**cobalt, "light": {**cobalt["light"], "muted-foreground": "oklch(0.7 0.01 262)"}}})
    refused("a palette with text that is hard to read is refused", [], "Pale, light: muted-foreground on background is hard to read")
    offer(project, {"Gap": {**cobalt, "dark": {name: value for name, value in cobalt["dark"].items() if name != "secondary"}}})
    refused("a palette that leaves out a colour is refused", [], "Gap has no dark value for secondary")
    no_warning = {mode: {name: value for name, value in colours.items() if name != "warning"} for mode, colours in cobalt.items()}
    offer(project, {"Gap": no_warning})
    refused("a palette that leaves out a status colour is refused", [], "Gap has no light value for warning")
    offer(project, {"Pale": {**cobalt, "light": {**cobalt["light"], "success": "oklch(0.7 0.12 150)"}}})
    refused("a success colour that is hard to read is refused", [], "Pale, light: success on background is hard to read")
    offer(project, {"Pale": {**cobalt, "light": {**cobalt["light"], "warning": "oklch(0.55 0.1 65)"}}})
    refused("a warning colour that is hard to read only on its own tint is refused", [], "Pale, light: warning on its own tint on background, as in a badge is hard to read", absent="warning on background is hard")
    main_only = {mode: {name: value for name, value in colours.items() if not FILLED_IN.match(name)} for mode, colours in cobalt.items()}
    offer(project, {"Dusk": {**main_only, "light": {**main_only["light"], "background": "oklch(0.8 0.01 262)"}}})
    refused("chart colours that would be hard to see are not filled in", [], "Dusk, light: chart-1, filled in from primary, on background is hard to see")
    offer(project, {"Shown": cobalt})
    refused("a palette cannot be called Shown", [], "Shown: pick another name")
    full, cobalt = cobalt, main_only
    offer(project, {"Cobalt": cobalt, "Forest": forest})
    refused("a font without the rupee sign is refused", ["fonts=golos-text", "chars=₹"], "Golos Text cannot write ₹")
    refused("a font whose numbers do not line up is refused", ["fonts=albert-sans"], "Albert Sans has numbers of different widths")
    refused("a font that does not exist is refused", ["fonts=nosuchfontx"], "no variable font called 'nosuchfontx'")

    done = run(["make", "looks", "fonts=geist mona-sans", "chars=₹"], project)
    results.append(expect(done.returncode == 0 and (bar / "bar.js").is_file() and not changed_files(project), "two palettes and two fonts are offered in the bar, and git sees no change", done.stdout + done.stderr))
    offered = json.loads((bar / "options.json").read_text())["palettes"]["Cobalt"] if (bar / "options.json").is_file() else {}
    whole = bool(offered) and all(len(cobalt[mode]) == 20 and set(offered[mode]) == set(full[mode]) for mode in ("light", "dark"))
    results.append(expect(whole, "a palette of 18 main colours plus success and warning is accepted, and the sidebar and chart colours are filled in", json.dumps(offered)))
    refused("offline, new fonts give a clear message and the old options stay", ["fonts=inter"], "Could not reach the package registry", OFFLINE)
    refused("a pick that was not offered is refused", ["pick=Cobalt, Arial"], "'Arial' is not one of the choices")
    offered_id = json.loads((bar / "groups.json").read_text())["id"]
    (bar / "shown.json").write_text(json.dumps({"id": offered_id, "shown": {"colour": "Cobalt", "font": "Geist", "corners": "Soft", "light or dark": "Light"}}))
    built = run(["pnpm", "build"], project / "frontend")
    leaked = [path.name for path in (project / "frontend/dist").rglob("*") if path.is_file() and any(word in path.read_bytes() for word in (b"/@looks/", b"data-shown", offered_id.encode()))]
    leaked += changed_files(project)
    (bar / "shown.json").unlink()
    results.append(expect(built.returncode == 0 and not leaked, "nothing of the bar or the saved look reaches the finished build or git", ", ".join(leaked) or built.stdout))

    refused("a pick that leaves out the font is refused", ["pick=Cobalt, Square"], "Also name the font")
    done = run(["make", "screen", "name=notes"], project)
    results.append(expect(done.returncode != 0 and "A look is still being chosen" in done.stdout, "no picture of a screen is taken while the bar is up", done.stdout + done.stderr))
    kept_bar = project / "frontend/.looks-kept"
    shutil.copytree(project / LOOKS, kept_bar)
    done = run(["make", "looks", "pick=none"], project)
    results.append(expect(done.returncode == 0 and not (project / LOOKS).exists() and not [path for path in changed_files(project) if ".looks-kept" not in path], "make looks pick=none keeps the old look and removes the bar", done.stdout + done.stderr))
    kept_bar.rename(project / LOOKS)

    webfont = '@import url("https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap");\n'
    customised = (project / STYLES).read_text().replace("\n@custom-variant", webfont + "\n@custom-variant", 1)
    customised = customised.replace("    --primary: oklch(0.205 0 0);\n", "    /* --primary: #111; */\n    --primary: oklch(0.205 0 0);\n", 1)
    (project / STYLES).write_text(customised)
    done = run(["make", "looks", "pick=Cobalt, Mona Sans, Square"], project)
    css = (project / STYLES).read_text()
    manifest = (project / "frontend/package.json").read_text()
    written = all(text in css for text in ("'Mona Sans Variable'", "--radius: 0.125rem;", f"--foreground: {cobalt['light']['foreground']};", f"--foreground: {cobalt['dark']['foreground']};"))
    results.append(expect(done.returncode == 0 and written and "mona-sans" in manifest and "geist" not in css + manifest, "make looks pick= writes the colours, font and corners and swaps the font package", done.stdout + done.stderr))
    blocks = {mode: dict(COLOUR.findall(css.split(f"\n{opener} {{", 1)[1].split("}", 1)[0])) for mode, opener in (("light", ":root"), ("dark", ".dark"))}
    results.append(expect(bool(offered) and all(blocks[mode].get(name) == value for mode in ("light", "dark") for name, value in offered[mode].items()), "every colour of the palette is written, in light and in dark, with the ones that were filled in", css[:3000]))
    untouched = webfont in css and "/* --primary: #111; */" in css and f"\n    --primary: {cobalt['light']['primary']};" in css
    results.append(expect(untouched, "a web font address and a commented-out colour in index.css stay whole", css[:900]))
    (project / STYLES).write_text(css.replace(webfont, "").replace("    /* --primary: #111; */\n", ""))
    results.append(expect(not (project / LOOKS).exists(), "the bar and the other options are gone"))
    done = run(["make", "check", "name=frontend-design,frontend-format,frontend-types,frontend-unused"], project)
    results.append(expect(done.returncode == 0, "the project passes its design, format, type and unused-package checks with the new look", done.stdout + done.stderr))
    done = guide_scan(project)
    results.append(expect(done.returncode == 0, "the design guide passes the rendered scan with the new look", done.stdout + done.stderr))
    reset(project)
    must(["pnpm", "install", "--frozen-lockfile", "--silent"], project / "frontend")
    results += shown_look(project, {"Cobalt": cobalt, "Forest": forest}, tinted(project, 30))
    reset(project)
    must(["pnpm", "install", "--frozen-lockfile", "--silent"], project / "frontend")
    print(f"\n{sum(results)} of {len(results)} behaviours of make looks confirmed")
    return 0 if all(results) else 1


INVOICES = NOTES_FRONTEND.parent / "invoices"
INVOICE_SAMPLE = """import type { Invoice, InvoicePage } from './schema'

const invoices: Invoice[] = [
  { id: 1, title: 'Lamp', created_at: '2026-12-01T09:00:00Z' },
  {
    id: 2,
    title: `Table for ${'a very long name '.repeat(8)}`.trim(),
    created_at: '2026-12-02T09:00:00Z',
  },
]

globalThis.addEventListener('hashchange', () => {
  globalThis.location.reload()
})

export function listInvoices(): Promise<InvoicePage> {
  const state = globalThis.location.hash
  if (state === '#error') {
    return Promise.reject(new Error('Made up'))
  }
  const items = state === '#empty' ? [] : invoices
  return Promise.resolve({ items, pages: items.length > 0 ? 1 : 0 })
}
"""


def command_screens(args: argparse.Namespace) -> int:
    project = project_path(args)
    reset(project)
    results = []
    kept = project / "design/invoices"
    names = sorted(f"{state}-{size}.png" for state in ("data", "empty", "error") for size in ("desktop", "phone"))

    def saved(folder: Path) -> list[str]:
        return sorted(path.name for path in folder.glob("*.png") if path.read_bytes().startswith(b"\x89PNG"))

    must(["make", "design-approved", "stock=1"], project)
    must(["make", "feature", "name=invoices"], project)
    replace("frontend/src/routes/__root.tsx", "      </AppHeader>\n", '        <AppHeaderLink to="/invoices">Invoices</AppHeaderLink>\n      </AppHeader>\n')(project)
    if is_rust(project):
        must(["make", "queries"], project)
    must(["make", "api-types"], project)
    done = run(["make", "screen-approved", "name=invoices"], project)
    results.append(expect(done.returncode != 0 and "sample.ts is missing" in done.stdout and not kept.exists(), "make screen-approved refuses a screen without made-up data", done.stdout + done.stderr))

    hooks = project / INVOICES / "hooks.ts"
    real = hooks.read_text()
    faked = replace_once(real, "import { createInvoice, listInvoices } from './api'\n", "import { createInvoice } from './api'\nimport { listInvoices } from './sample'\n", hooks)
    hooks.write_text(replace_once(faked, "() => listInvoices(search)", "listInvoices", hooks))
    sample = project / INVOICES / "sample.ts"
    sample.write_text(INVOICE_SAMPLE)
    tests = project / INVOICES / "invoices.test.tsx"
    copied = tests.read_text()
    tests.write_text(
        "import { screen } from '@testing-library/react'\nimport { expect, test } from 'vitest'\n\nimport { renderPage } from '@/test/render'\n\n"
        "test('lists the invoices', async () => {\n  renderPage('/invoices')\n\n  expect(await screen.findByText('Lamp')).toBeVisible()\n})\n"
    )
    create("design/invoices.design/one.html", "<p>A layout</p>\n")(project)
    create("design/invoices/brief.md", "# Invoices\n")(project)
    done = run(["make", "verify-fast"], project)
    results.append(expect(done.returncode == 0, "the quick checks pass with made-up data, so an agent can stop and ask", done.stdout + done.stderr))
    done = run(["make", "check", "name=no-sample-data"], project)
    results.append(expect(done.returncode != 0 and "still feeds made-up data" in done.stdout, "make verify fails while made-up data is left", done.stdout + done.stderr))
    done = run(["make", "screen", "name=invoices"], project)
    results.append(expect(done.returncode == 0 and saved(project / "frontend/test-results/screens/invoices") == names and not saved(kept), "make screen takes six pictures and approves nothing", done.stdout + done.stderr))
    done = run(["make", "screen-approved", "name=invoices"], project)
    results.append(expect(done.returncode == 0 and saved(kept) == names, "make screen-approved keeps six pictures beside the brief", done.stdout + done.stderr))
    listed = changed_files(project)
    results.append(expect("design/invoices/brief.md" in listed and "design/invoices/data-phone.png" in listed and not [path for path in listed if ".design/" in path], "git keeps the brief and the pictures and ignores the canvas", "\n".join(listed)))
    done = run(["make", "check", "name=ratchet"], project)
    report = (project / ".verify/ratchet.txt").read_text()
    results.append(expect(done.returncode == 0 and "pictures of approved screens changed" in report and "design/invoices/data-phone.png" in report, "the pull request summary lists the approved pictures", report))
    before = {name: (kept / name).read_bytes() for name in names}
    sample.write_text(INVOICE_SAMPLE.replace("state === '#empty' ? [] : invoices", "invoices"))
    done = run(["make", "screen-approved", "name=invoices"], project)
    results.append(expect(done.returncode != 0 and "says the same as the data one" in done.stdout and before == {name: (kept / name).read_bytes() for name in names}, "made-up data that ignores #empty is refused and the kept pictures stay", done.stdout + done.stderr))

    sample.unlink()
    hooks.write_text(real)
    tests.write_text(copied)
    if not is_rust(project):
        must(["make", "migration", "m=add invoices"], project)
    done = run(["make", "verify"], project)
    results.append(expect(done.returncode == 0, "every check passes once the screen uses the real API", done.stdout[-5000:] + done.stderr))
    reset(project)
    shutil.rmtree(project / "design/invoices.design", ignore_errors=True)
    print(f"\n{sum(results)} of {len(results)} screen-first behaviours confirmed")
    return 0 if all(results) else 1


FREEZE_SPEC = "frontend/e2e/freeze.spec.ts"
FREEZE_HELPERS = """import { existsSync, writeFileSync } from 'node:fs'

import { expect, type Page } from '@playwright/test'

const mark = '../.verify/froze-before'

export async function openNotes(page: Page): Promise<void> {
  await page.goto('/notes')
  await expect(page.getByRole('heading', { name: 'Notes' })).toBeVisible()
}

export function firstTime(): boolean {
  const first = !existsSync(mark)
  writeFileSync(mark, '')
  return first
}

export async function lockUp(page: Page): Promise<void> {
  await page.evaluate(() => {
    setTimeout(() => {
      while (performance.now() > 0) {
        performance.now()
      }
    }, 0)
  })
}
"""
LOCKS_ONCE = """
test('a page that locks up once', async ({ page }) => {
  await openNotes(page)
  await (firstTime() ? lockUp(page) : Promise.resolve())
  await expectCleanDesign(page)
})
"""
LOCKS_ALWAYS = """
test('a page that locks up every time', async ({ page }) => {
  test.setTimeout(6_000)
  await openNotes(page)
  await lockUp(page)
  await expectCleanDesign(page)
})
"""
TOO_PALE = """
test('a page that is too pale', async ({ page }) => {
  await openNotes(page)
  await page.addStyleTag({ content: 'body * { color: #ddd !important }' })
  await expectCleanDesign(page)
})
"""
WRONG_AND_LOCKED = """
test('a page that is wrong and then locks up', async ({ page }) => {
  test.setTimeout(6_000)
  await openNotes(page)
  expect.soft(await page.title()).toBe('Another name')
  await lockUp(page)
  await expectCleanDesign(page)
})
"""
CLOSES_LATE_ONCE = """
const slowToClose = test.extend({
  context: async ({ context }, use) => {
    await use(context)
    await (firstTime() ? new Promise(() => undefined) : Promise.resolve())
  },
})

slowToClose('a browser that freezes while closing', async ({ page }) => {
  slowToClose.setTimeout(6_000)
  await openNotes(page)
})
"""


def freeze_spec(*tests: str) -> str:
    body = "".join(tests)
    helpers = ", ".join(name for name in ("firstTime", "lockUp", "openNotes") if f"{name}(" in body)
    imports = ["import { test } from '../browser-test.ts'"]
    if "expectCleanDesign(" in body:
        imports.append("import { expectCleanDesign } from '../design-scan.ts'")
    imports.append(f"import {{ {helpers} }} from './freeze.ts'")
    playwright = "import { expect } from '@playwright/test'\n\n" if "expect." in body else ""
    return playwright + "\n".join(imports) + "\n" + body


def command_freezes(args: argparse.Namespace) -> int:
    project = project_path(args)
    if is_rust(project):
        raise SystemExit("The Rust e2e and verify do not recognise a frozen browser yet. Remove this line once they do.")
    reset(project)
    results = []
    mark, log, pictures = project / ".verify/froze-before", project / ".verify/browser-tests.log", project / "frontend/test-results"
    again, stuck = "will run once more, in a new browser", "The browser froze. This is not a design problem"
    must(["make", "check", "name=database"], project)

    def plant(*tests: str) -> None:
        create("frontend/e2e/freeze.ts", FREEZE_HELPERS)(project)
        create(FREEZE_SPEC, freeze_spec(*tests))(project)
        mark.unlink(missing_ok=True)

    def browser_tests(*tests: str) -> tuple[int, str, str]:
        for spec in (project / "frontend/e2e").glob("*.spec.ts"):
            spec.unlink()
        plant(*tests)
        done = run(["make", "check", "name=browser-tests"], project)
        shown = done.stdout + done.stderr
        return done.returncode, shown, with_kept_logs(project, shown)

    code, shown, whole = browser_tests(LOCKS_ALWAYS)
    results.append(expect(code != 0 and stuck in shown and "Fix the user flow" not in shown and again in whole, "a page that locks up every time fails, and is not called a design problem", shown))
    code, shown, whole = browser_tests(TOO_PALE)
    results.append(expect(code != 0 and "low-contrast" in whole and "Fix the user flow" in shown and again not in whole, "a real design problem fails at once", shown))
    code, shown, whole = browser_tests(WRONG_AND_LOCKED)
    results.append(expect(code != 0 and "Another name" in whole and "page.screenshot: " in whole and "Fix the user flow" in shown and again not in whole, "a test that is wrong and then freezes counts as wrong", shown))
    code, shown, whole = browser_tests(LOCKS_ALWAYS, TOO_PALE)
    results.append(expect(code != 0 and "low-contrast" in whole and "page.screenshot: " in whole and "Fix the user flow" in shown and again not in whole, "a freeze beside a real failure is not run again", shown))
    listed = [line for line in shown.splitlines() if "freeze.spec.ts:" in line and ("every time: TimeoutError: page.screenshot" in line or "every time: Error: page.screenshot" in line or "too pale: Error: The rendered page has design problems" in line)]
    results.append(expect(len(listed) == 2 and "2 tests failed:" in shown, "the end of the output has one line for each failed test, with its error", shown))
    results.append(expect(log.is_file(), "a failed check keeps its whole log", shown))
    code, shown, whole = browser_tests("\nconst broken: number = 'text'\n")
    results.append(expect(code != 0 and "TS2322" in whole and "Fix the user flow" in shown and again not in whole, "an app that does not build is not run again", shown))
    code, shown, whole = browser_tests(CLOSES_LATE_ONCE)
    results.append(expect(code == 0 and "The browser froze in 1 test, and it passed the second time" in shown, "a browser that freezes once while closing passes the second time, and says so", shown))
    results.append(expect(not log.exists(), "a check that passes removes its old log", shown))

    reset(project)
    plant(LOCKS_ONCE)
    done = run(["make", "verify"], project)
    results.append(expect(done.returncode == 0 and "The browser froze in 1 test, and it passed the second time" in done.stdout, "make verify passes when a page locks up once, and says so", done.stdout + done.stderr))
    folder = "freeze-a-page-that-locks-up-once-chromium"
    kept = (pictures / folder / "screen-1280.png").is_file() and (pictures / "froze" / folder / "trace.zip").is_file()
    others = (pictures / "notes-the-empty-list-looks-right-chromium/screen-1280.png").is_file()
    results.append(expect(kept and others, "both tries of the frozen test and the pictures of the other tests are kept", "\n".join(sorted(str(path.relative_to(pictures)) for path in pictures.rglob("*")))))
    reset(project)
    mark.unlink(missing_ok=True)
    print(f"\n{sum(results)} of {len(results)} frozen browser behaviours confirmed")
    return 0 if all(results) else 1


def fast_run(project: Path) -> tuple[int, float, str]:
    started = time.monotonic()
    done = run(["make", "verify-fast"], project)
    return done.returncode, time.monotonic() - started, done.stdout + done.stderr


def full_run_behaviours(project: Path) -> list[bool]:
    def times() -> dict[str, float]:
        return {str(path): path.stat().st_mtime for path in (project / "backend/crates").rglob("*.rs")}

    results = []
    first = run(["make", "verify"], project)
    before = times()
    again = run(["make", "verify"], project)
    touched = [name for name, time_ in times().items() if before.get(name) != time_]
    results.append(expect(first.returncode == again.returncode == 0 and not touched, "a full run never marks source files as changed", ", ".join(touched) or again.stdout))
    skipped = re.findall(r"ok +(\S+) +unchanged", again.stdout)
    proofs = ["lean-translation", "lean-proofs"] if (project / "backend/hax.toml").is_file() else []
    results.append(expect(skipped == proofs, f"a full run skips only unchanged proofs: {', '.join(skipped) or 'none here'}", again.stdout))
    if proofs:
        wrong_page_count(project)
        broken = run(["make", "verify"], project)
        results.append(expect("FAIL   lean-proofs" in broken.stdout, "a full run proves a changed rule again", broken.stdout))
        reset(project)
    return results


def command_cache(args: argparse.Namespace) -> int:
    project = project_path(args)
    stack = stack_of(project)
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

    edited = project / stack.service
    edited.write_text(edited.read_text().replace(*stack.signature))
    code, seconds, output = fast_run(project)
    reran_backend = not re.search(rf"{stack.compiled_check}\s+unchanged", output)
    kept_frontend = bool(re.search(r"frontend-tests\s+unchanged", output))
    results.append(expect(code == 0 and reran_backend and kept_frontend, f"a backend edit reruns the backend checks only ({seconds:.2f}s)", output))
    reset(project)

    edited = project / NOTES_EMPTY
    edited.write_text(edited.read_text().replace("No notes yet.", "No notes yet. "))
    code, seconds, output = fast_run(project)
    reran_frontend = not re.search(r"frontend-tests\s+unchanged", output)
    kept_backend = bool(re.search(rf"{stack.compiled_check}\s+unchanged", output))
    results.append(expect(reran_frontend and kept_backend, f"a frontend edit reruns the frontend checks only ({seconds:.2f}s)", output))
    reset(project)

    missed = []
    wanted = [c for c in canaries_for(project) if c.check in fast_checks]
    for canary in wanted:
        reset(project)
        fast_run(project)
        canary.mutate(project)
        code, seconds, output = fast_run(project)
        output = with_kept_logs(project, output)
        if not (code != 0 and f"FAIL   {canary.check}" in output and canary.expect in output):
            missed.append(canary.name)
            print(f"MISSED  {canary.name} ({canary.check})")
            print("        " + "\n        ".join(output.strip().splitlines()[-12:]))
    results.append(expect(not missed, f"{len(wanted) - len(missed)} of {len(wanted)} planted mistakes still fail the quick run right after a skipped, passing run", ", ".join(missed)))

    reset(project)
    code, seconds, output = fast_run(project)
    results.append(expect(code == 0, f"undoing the mistake passes again ({seconds:.2f}s)", output))

    fresh = {"VERIFY_NO_CACHE": "1"}
    route_file, route, moved_route = stack.route
    router = project / route_file
    stale_passes, stale_failures = 0, 0
    for _ in range(4):
        original = router.read_text()
        router.write_text(original.replace(route, moved_route))
        broken = run(["make", "check", "name=api-contract"], project)
        router.write_text(original)
        mended = run(["make", "verify-fast"], project, env=fresh)
        stale_failures += int(broken.returncode == 0 or mended.returncode != 0)
        service = project / stack.service
        good = service.read_text()
        service.write_text(good.replace(*stack.wrong_type))
        wrong = run(["make", "verify-fast"], project, env=fresh)
        service.write_text(good)
        stale_passes += int(wrong.returncode == 0 or stack.compiled_check not in wrong.stdout.split("NOT VERIFIED")[-1])
        run(["make", "verify-fast"], project, env=fresh)
    results.append(expect(stale_failures == 0 and stale_passes == 0, "same-size edits made and undone within a second never leave a stale result (4 rounds)", f"stale failures {stale_failures}, stale passes {stale_passes}"))
    done = run(["make", "verify-fast"], project, env={"VERIFY_NO_CACHE": "1"})
    results.append(expect(done.returncode == 0 and "unchanged" not in done.stdout, "VERIFY_NO_CACHE=1 runs every check", done.stdout))
    done = run(["make", "verify-fast"], project, env={"CI": "true"})
    results.append(expect(done.returncode == 0 and "unchanged" not in done.stdout, "CI runs every check", done.stdout))
    if is_rust(project):
        results += full_run_behaviours(project)
    print(f"\n{sum(results)} of {len(results)} skip-if-unchanged behaviours confirmed")
    return 0 if all(results) else 1


OLD_PYTHON = "import os\n\nimport starlette\n\n\ndef old(value):\n    # why\n    return starlette, value\n"
OLD_TYPESCRIPT = "export function old(value) {\n  // why\n  return value == 1\n}\n"
OLD_SCREEN = "export function OldScreen() {\n  return <p className=\"text-red-500\">Old</p>\n}\n"
WORSE_SCREEN = OLD_SCREEN + "\nexport function WorseScreen() {\n  return <p className=\"text-red-500\">Worse</p>\n}\n"
OLD_STYLES = ".old-row {\n  color: red;\n}\n"
OLD_PLACES = {
    "backend/app/core/old.py": OLD_PYTHON,
    "backend/app/helpers.py": "VALUE = 1\n",
    "frontend/src/lib/old.ts": OLD_TYPESCRIPT,
    "frontend/src/features/notes/components/old-screen.tsx": OLD_SCREEN,
    "frontend/src/features/notes/components/old.css": OLD_STYLES,
}
CHECKS_WITH_BASELINE = (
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
)


def command_baseline(args: argparse.Namespace) -> int:
    project = project_path(args)
    if is_rust(project):
        print("The baseline is for Python projects only, so there is nothing to test here.")
        return 0
    reset(project)
    started_at = must(["git", "rev-parse", "HEAD"], project).strip()
    file = project / "baseline.json"
    results = []

    def check(*names: str) -> subprocess.CompletedProcess[str]:
        return run(["make", "check", f"name={','.join(names)}"], project)

    def make(*words: str) -> subprocess.CompletedProcess[str]:
        return run(["make", *words], project)

    def record(condition: bool, label: str, done: subprocess.CompletedProcess[str] | None = None) -> None:
        results.append(expect(condition, label, done.stdout + done.stderr if done else ""))

    def commit(message: str) -> None:
        must(["git", "add", "-A"], project)
        must(["git", "commit", "-q", "--no-verify", "-m", message], project)

    def ratchet(**extra: str) -> subprocess.CompletedProcess[str]:
        return run(script(project, "ratchet"), project, extra)

    try:
        done = make("baseline")
        record(done.returncode == 0 and not file.exists(), "a clean project gets no baseline", done)

        for path, text in OLD_PLACES.items():
            create(path, text)(project)
        commit("a project with old problems")
        done = check(*CHECKS_WITH_BASELINE)
        failed = {name for name in CHECKS_WITH_BASELINE if f"FAIL   {name} " in done.stdout}
        record(failed == set(CHECKS_WITH_BASELINE), "without a baseline, each of the ten checks fails on an old problem", done)

        done = make("baseline")
        held = set(json.loads(file.read_text())["checks"]) if file.is_file() else set()
        record(done.returncode == 0 and held == set(CHECKS_WITH_BASELINE), "make baseline counts old problems for all ten checks", done)
        done = ratchet()
        record(done.returncode == 0 and "a first baseline.json" in done.stdout, "a first baseline is listed for a person", done)
        done = ratchet(RATCHET_STRICT="1")
        record(done.returncode != 0 and "a first baseline.json" in done.stdout, "on a pull request, a first baseline needs a person", done)
        commit("baseline")
        done = check(*CHECKS_WITH_BASELINE, "frontend-build")
        record(done.returncode == 0, "with it, the ten checks pass, and so does the build", done)

        python, screen_file, types = (project / path for path in ("backend/app/core/old.py", "frontend/src/features/notes/components/old-screen.tsx", "frontend/src/lib/old.ts"))
        python.write_text(OLD_PYTHON + "\n\ndef worse(value):\n    # again\n    return value\n")
        screen_file.write_text(WORSE_SCREEN)
        types.write_text(OLD_TYPESCRIPT + "\nexport function worse(other) {\n  return other\n}\n")
        worse = ("no-comments-python", "backend-lint", "backend-types", "frontend-design", "frontend-types")
        done = check(*worse)
        record(all(f"FAIL   {name} " in done.stdout for name in worse) and "allows 1" in done.stdout, "one more problem in the same file fails", done)
        done = make("baseline")
        record(done.returncode != 0 and "got worse" in done.stdout and not run(["git", "diff", "--name-only", "--", "baseline.json"], project).stdout, "make baseline refuses to raise a count", done)
        reset(project)

        create("backend/app/core/fresh.py", "import os\n")(project)
        create("frontend/src/features/notes/components/fresh.css", OLD_STYLES)(project)
        done = check("backend-lint", "frontend-design")
        record("FAIL   backend-lint " in done.stdout and "FAIL   frontend-design " in done.stdout and "allows 0" in done.stdout, "the first problem in a new file fails", done)
        reset(project)

        python.write_text(OLD_PYTHON.replace("    # why\n", ""))
        done = make("baseline")
        lowered = "no-comments-python" not in json.loads(file.read_text())["checks"]
        python.write_text(OLD_PYTHON)
        again = check("no-comments-python")
        record(done.returncode == 0 and lowered and again.returncode != 0, "a problem that was fixed cannot come back", again)
        reset(project)

        text = file.read_text()
        file.write_text(text.replace('"comment": 1', '"comment": 2', 1))
        done = ratchet()
        record(done.returncode != 0 and "allows more than on the base branch" in done.stdout, "raising a count by hand fails the diff check", done)
        file.write_text("{}\n")
        done = check("backend-lint")
        record(done.returncode != 0 and "cannot be read" in done.stdout, "a damaged baseline fails", done)
        reset(project)

        must(["git", "switch", "-q", "-c", "moving"], project)
        moved = project / "backend/app/core/older.py"
        python.rename(moved)
        done = check("backend-lint")
        record(done.returncode != 0 and "run `make baseline`" in done.stdout, "a renamed file fails, and the message says what to run", done)
        done = make("baseline")
        after = check("backend-lint", "ratchet")
        record(done.returncode == 0 and after.returncode == 0 and "older.py" in file.read_text() and "core/old.py" not in file.read_text(), "after make baseline, its count has moved with it", after)
        reset(project)

        health, inside, outside = (project / path for path in ("backend/tests/test_health.py", "backend/app/core/tests/test_health.py", "docs/test_health.py"))
        for target in (inside, outside):
            target.parent.mkdir(parents=True, exist_ok=True)
        health.rename(inside)
        done = ratchet()
        record(done.returncode == 0, "a test that only moved is not a deleted test", done)
        weaker = inside.read_text()
        inside.write_text(re.sub(r"^    assert .*\n(?=    assert)", "", weaker, count=1, flags=re.MULTILINE))
        done = ratchet()
        record("tests that check less than before" in done.stdout, "a moved test that checks less is listed", done)
        inside.rename(outside)
        done = ratchet()
        record(done.returncode != 0 and "test file deleted" in done.stdout, "a test moved to where it never runs is still a deleted test", done)
        reset(project)
        must(["git", "switch", "-q", "main"], project)

        create("backend/app/core/broken.py", "def broken(:\n")(project)
        done = check("backend-lint", "backend-types")
        wrote = make("baseline")
        record("FAIL   backend-lint " in done.stdout and "FAIL   backend-types " in done.stdout and wrote.returncode != 0, "a tool that cannot finish fails the check, and nothing is counted", wrote)
        reset(project)
        create("app.json", '{"name": "x", "design": "maybe"}\n')(project)
        create("frontend/src/lib/conflict.ts", "<<<<<<< before updating\n")(project)
        done = check("structure")
        wrote = make("baseline")
        record(done.returncode != 0 and wrote.returncode != 0, "a baseline cannot hold a merge conflict or a broken design setting", wrote)
        reset(project)

        def edit(path: Path) -> subprocess.CompletedProcess[str]:
            return hook(project, "post-edit.sh", {"tool_input": {"file_path": str(path)}})

        done = edit(python)
        python.write_text(python.read_text() + "\n\n# another\n")
        after = edit(python)
        record(done.returncode == 0 and after.returncode == 2 and "Comments" in after.stderr, "the edit hook allows the old problems in a Python file and reports a new one", after)
        done = edit(screen_file)
        screen_file.write_text(WORSE_SCREEN)
        after = edit(screen_file)
        record(done.returncode == 0 and after.returncode == 2 and "Design problems" in after.stderr, "the same for a screen", after)
        styles = project / "frontend/src/features/notes/components/old.css"
        done = edit(styles)
        styles.write_text(OLD_STYLES * 2)
        after = edit(styles)
        record(done.returncode == 0 and after.returncode == 2, "the same for a stylesheet", after)
        reset(project)

        done = make("verify-fast")
        file.write_text(file.read_text().replace('"F401": 1', '"F401": 0', 1))
        after = make("verify-fast")
        record(done.returncode == 0 and "FAIL   backend-lint " in after.stdout, "the quick checks pass, and notice a lower count after a skipped run", after)
        reset(project)

        answers = project / ".copier-answers.yml"
        python.write_text(OLD_PYTHON + "\n\n# another\n")
        done = make("baseline", "update=1")
        record(done.returncode != 0 and "no new rules have arrived" in done.stdout, "update=1 is refused while the template is the same", done)
        answers.write_text(re.sub(r"^_commit:.*$", "_commit: v9.9.9", answers.read_text(), flags=re.MULTILINE))
        done = make("baseline", "update=1")
        listed = ratchet()
        strict = ratchet(RATCHET_STRICT="1")
        record(done.returncode == 0 and listed.returncode == 0 and strict.returncode != 0 and "came from its new rules" not in strict.stdout, "after a template update it is accepted, and a person has to agree", strict)
        reset(project)

        done = make("debt")
        one = make("debt", "name=notes")
        record("notes" in done.stdout and "old problem" in done.stdout and "old-screen.tsx" in one.stdout, "make debt lists what is left, by area and by file", done)
        done = run(script(project, "doctor"), project)
        record("baseline.json allows" in done.stdout, "make doctor says how many are left", done)

        for path in OLD_PLACES:
            (project / path).unlink()
        done = make("baseline")
        record(done.returncode == 0 and not file.exists(), "when everything is fixed, the baseline goes away", done)
    finally:
        must(["git", "switch", "-q", "main"], project)
        must(["git", "reset", "-q", "--hard", started_at], project)
        reset(project)
        run(["git", "branch", "-q", "-D", "moving"], project)
    print(f"\n{sum(results)} of {len(results)} baseline behaviours confirmed")
    return 0 if all(results) else 1


def edit_json(path: Path, change: Callable[[Any], None]) -> None:
    document = json.loads(path.read_text())
    change(document)
    path.write_text(json.dumps(document, indent=2) + "\n")


def command_refactor(args: argparse.Namespace) -> int:
    project = project_path(args)
    if is_rust(project):
        print("The refactor skill is for Python projects only, so there is nothing to test here.")
        return 0
    reset(project)
    started_at = must(["git", "rev-parse", "HEAD"], project).strip()
    results = []
    spec, service = project / NOTES_E2E, project / SERVICE
    api_test = project / NOTES_BACKEND / "tests/test_api.py"
    contract = project / "backend/openapi.json"
    before = project / "design/notes/before"

    def record(condition: bool, label: str, done: subprocess.CompletedProcess[str] | None = None) -> None:
        results.append(expect(condition, label, done.stdout + done.stderr if done else ""))

    def commit(message: str) -> None:
        must(["git", "add", "-A"], project)
        must(["git", "commit", "-q", "--no-verify", "-m", message], project)

    def ratchet(**extra: str) -> subprocess.CompletedProcess[str]:
        return run(script(project, "ratchet"), project, extra)

    def allowed(label: str) -> None:
        done = ratchet()
        record(done.returncode == 0, label, done)
        reset(project)

    def refused(why: str, label: str) -> None:
        done = ratchet()
        record(done.returncode != 0 and "on a refactor/ branch" in done.stdout and why in done.stdout, label, done)
        reset(project)

    def pictures(save: str, name: str = "notes") -> subprocess.CompletedProcess[str]:
        return run(["make", "pictures", f"name={name}", f"save={save}"], project)

    def read_note(document: Any) -> Any:
        return document["components"]["schemas"]["NoteRead"]

    def create_note(document: Any) -> Any:
        return document["components"]["schemas"]["NoteCreate"]

    try:
        spec.write_text(spec.read_text().replace("expectCleanDesign", "keepPicture"))
        commit("record what notes does")
        if not args.quick:
            done = pictures("before", "nothing")
            record(done.returncode != 0 and "There are:" in done.stdout, "make pictures names the browser tests there are", done)
            done = pictures("after")
            record(done.returncode != 0 and "no pictures from before" in done.stdout, "save=after needs pictures from before", done)
            done = pictures("before")
            taken = {path.name: path.read_bytes() for path in before.glob("*.png")}
            record(done.returncode == 0 and any("-1280" in name for name in taken) and any("-390" in name for name in taken), "save=before keeps pictures at both widths", done)
            commit("pictures")
            done = pictures("before")
            record(done.returncode == 0 and not run(["git", "status", "--porcelain"], project).stdout, "taking them again gives the same pictures", done)
        else:
            create("design/notes/before/list--screen-1280.png", "a picture")(project)
            commit("pictures")

        must(["git", "switch", "-q", "-c", "refactor/notes"], project)
        service.write_text(service.read_text().replace("def list_notes(", "def helper() -> int:\n    return 1\n\n\ndef list_notes(", 1))
        spec.write_text(spec.read_text().replace("keepPicture", "expectCleanDesign") + "\ntest('something new', async ({ page }) => {\n  await page.goto('/notes')\n  await expect(page.getByRole('main')).toBeVisible()\n})\n")
        edit_json(contract, lambda document: read_note(document)["properties"].update(pinned={"type": "boolean"}))
        allowed("changed code, a new test, a new field and expectCleanDesign for keepPicture are fine")

        folder = project / "backend/app/features/notes/tests/api"
        folder.mkdir()
        api_test.rename(folder / "test_api.py")
        moved = folder / "test_api.py"
        moved.write_text("from app.core.base import Base as Base\n" + moved.read_text())
        allowed("an API test may move and change its imports")

        spec.write_text(spec.read_text().replace("'No notes yet.'", "'Nothing here.'"))
        refused("notes.spec.ts was edited", "a changed browser test is refused")
        text = spec.read_text()
        spec.write_text(text.replace("  await expect(page.getByLabel('Title')).toHaveValue('')\n", "", 1))
        refused("notes.spec.ts was edited", "a browser test that checks less is refused")
        spec.write_text(spec.read_text().replace("  await page.goto('/notes')\n", "  await page.goto('/notes')\n  await page.reload()\n", 1))
        refused("notes.spec.ts was edited", "a step added inside a browser test is refused")
        api_test.write_text(api_test.read_text().replace("201", "200", 1))
        refused("test_api.py was edited", "a changed API test is refused")

        edit_json(contract, lambda document: read_note(document)["properties"].pop("created_at"))
        refused("created_at is gone", "a field that left the API is refused")
        edit_json(contract, lambda document: read_note(document)["properties"]["id"].update(type="string"))
        refused(".id was", "a field of another type is refused")
        edit_json(contract, lambda document: document["paths"].pop("/api/notes"))
        refused("GET /api/notes is gone", "an address that left the API is refused")
        edit_json(contract, lambda document: (create_note(document)["properties"].update(owner={"type": "string"}), create_note(document)["required"].append("owner")))
        refused(".owner is now needed", "a new field that callers must send is refused")
        edit_json(contract, lambda document: create_note(document)["properties"].update(owner={"type": "string"}))
        allowed("a new field that callers may leave out is fine")
        edit_json(contract, lambda document: document["components"]["schemas"].update(Renamed=document["components"]["schemas"].pop("NoteRead")))
        contract.write_text(contract.read_text().replace("schemas/NoteRead", "schemas/Renamed"))
        allowed("a type in the API may get another name")

        create("backend/migrations/versions/20990101_0000_aaaaaaaaaaaa_more.py", "def upgrade() -> None:\n    pass\n")(project)
        refused("changes the database", "a migration is refused")
        next(before.glob("*.png")).write_bytes(b"other")
        refused("how the page looked before", "a changed picture from before is refused")

        spec.write_text(spec.read_text().replace("'No notes yet.'", "'Nothing here.'"))
        must(["git", "switch", "-q", "-c", "copy-change"], project)
        done = ratchet()
        elsewhere = ratchet(GITHUB_HEAD_REF="refactor/notes")
        record(done.returncode == 0 and elsewhere.returncode != 0, "other branches may edit tests, and on GitHub the pull request's branch counts", done)
        reset(project)
        must(["git", "switch", "-q", "refactor/notes"], project)

        if not args.quick:
            done = pictures("before")
            record(done.returncode != 0 and "before the refactor" in done.stdout, "save=before is refused on a refactor/ branch", done)
            empty = project / NOTES_EMPTY
            empty.write_text(empty.read_text().replace("No notes yet.", "Nothing here."))
            done = pictures("after")
            record(done.returncode != 0 and "No picture was saved" in done.stdout and not (project / "design/notes/after").exists(), "nothing is saved when the browser test fails", done)
            reset(project)
            header = project / PAGE_HEADER
            header.write_text(header.read_text().replace("<h1", '<h1 className="text-destructive"', 1))
            done = pictures("after")
            page = project / "design/notes/compare.html"
            compared = page.read_text() if page.is_file() else ""
            names = [path.name for path in before.glob("*.png")]
            record(done.returncode == 0 and len(names) > 1 and all(f'src="{side}/{name}"' in compared for name in names for side in ("before", "after")) and "<h2>The empty list looks right, 1280 pixels wide</h2>" in compared, "save=after puts every changed picture beside the one from before", done)
            reset(project)
            done = pictures("after")
            record(done.returncode == 0 and "0 of " in done.stdout, "without a change in the page, no picture differs", done)
    finally:
        reset(project)
        must(["git", "switch", "-q", "main"], project)
        must(["git", "reset", "-q", "--hard", started_at], project)
        for branch in ("refactor/notes", "copy-change"):
            run(["git", "branch", "-q", "-D", branch], project)
    print(f"\n{sum(results)} of {len(results)} refactor behaviours confirmed")
    return 0 if all(results) else 1


FOR_PYTHON, FOR_RUST, END = "{% if backend == 'python' %}", "{% if backend == 'rust' %}", "{% endif %}"


def copy_template(target: Path) -> None:
    excluded = ["node_modules", ".venv", "target", "__pycache__", ".verify", "dist", ".git", "*.tsbuildinfo", ".pytest_cache", ".mypy_cache", ".ruff_cache", "coverage", "test-results"]
    must(["rsync", "-a", "--delete", *[f"--exclude={name}" for name in excluded], f"{REPO}/", f"{target}/"], REPO)


def before_app_files_were_safe(template: Path) -> None:
    questions = template / "copier.yml"
    questions.write_text("".join(line for line in questions.read_text().splitlines(keepends=True) if "_copier_operation" not in line))


def before_rust_existed(template: Path) -> None:
    questions = template / "copier.yml"
    asked = re.sub(r"^(backend|proofs):\n(?:[ \t]+.*\n)+", "", questions.read_text(), flags=re.MULTILINE)
    questions.write_text("".join(line for line in asked.splitlines(keepends=True) if "backend ==" not in line))
    for path in sorted((template / "template").rglob("*"), key=lambda path: len(path.parts), reverse=True):
        if FOR_RUST in path.name:
            shutil.rmtree(path) if path.is_dir() else path.unlink()
        elif FOR_PYTHON in path.name:
            path.rename(path.with_name(path.name.replace(FOR_PYTHON, "").replace(END, "")))


def release(template: Path, version: str) -> None:
    must(["git", "add", "-A"], template)
    must(["git", "commit", "-q", "--allow-empty", "-m", version], template)
    must(["git", "tag", version], template)


def update_from_template(project: Path) -> subprocess.CompletedProcess[str]:
    done = run(["uvx", "copier", "update", "--defaults"], project)
    must(["git", "add", "-A"], project)
    must(["git", "commit", "-q", "--no-verify", "--allow-empty", "-m", "updated"], project)
    return done


def command_update(args: argparse.Namespace) -> int:
    results = []
    stack = RUST if args.backend == "rust" else PYTHON
    with tempfile.TemporaryDirectory() as scratch:
        template = Path(scratch) / "template-repo"
        project = Path(scratch) / "project"
        copy_template(template)
        before_app_files_were_safe(template)
        if stack is PYTHON:
            before_rust_existed(template)
        source = template / "template" / "frontend" / "src"
        (source / "lib" / "leaving.ts").write_text("export const leaving = 1\n")
        must(["git", "init", "-q", "-b", "main"], template)
        release(template, "v0.1.0")

        copier_copy(template, project, name="Update Probe", backend=args.backend)
        must(["git", "init", "-q", "-b", "main"], project)
        must(["git", "add", "-A"], project)
        must(["git", "commit", "-q", "--no-verify", "-m", "generated"], project)
        answers = (project / ".copier-answers.yml").read_text()
        results.append(expect("v0.1.0" in answers, "the generated project records the template version", answers))

        makefile = project / "Makefile"
        makefile.write_text(makefile.read_text() + "\nhello: ## A project-owned command\n\t@echo hello\n")
        entry = RUST_API if stack is RUST else Path("backend/app/main.py")
        mine = project / entry
        mine.write_text(mine.read_text() + "\nPROJECT_CHANGE\n")
        leaving = project / "frontend/src/lib/leaving.ts"
        leaving.write_text(leaving.read_text() + "export const mine = 2\n")
        for folder in (NOTES_CRATE if stack is RUST else NOTES_BACKEND, NOTES_FRONTEND):
            shutil.rmtree(project / folder)
        for file in ("frontend/src/routes/notes.tsx", NOTES_E2E):
            (project / file).unlink()
        must(["git", "add", "-A"], project)
        must(["git", "commit", "-q", "--no-verify", "-m", "project changes"], project)

        made_for = f"{{% if backend == '{args.backend}' %}}"
        copy_template(template)
        owned = template / "template" / f"{made_for}verify.mk{{% endif %}}"
        owned.write_text(owned.read_text() + "\nnew-in-v2: ## Added by the template\n\t@echo new\n")
        folder = f"{made_for}backend{{% endif %}}" if stack is RUST else "backend"
        theirs = template / "template" / folder / entry.relative_to("backend")
        theirs.write_text(theirs.read_text() + "\nTEMPLATE_CHANGE\n")
        (source / "lib" / "arriving.ts").write_text("export const arriving = 1\n")
        (source / "features/notes/components/note-arriving.tsx").write_text("export const arriving = 1\n")
        release(template, "v0.2.0")

        updated = update_from_template(project)
        results.append(expect(updated.returncode == 0, "copier update runs", updated.stdout + updated.stderr))
        results.append(expect("new-in-v2" in (project / "verify.mk").read_text(), "a template-owned file receives the new rule"))
        results.append(expect("hello:" in makefile.read_text(), "the project-owned Makefile keeps its own command"))
        after = mine.read_text() if mine.is_file() else ""
        results.append(expect("PROJECT_CHANGE" in after and "TEMPLATE_CHANGE" not in after, "application code is left alone"))
        results.append(expect("v0.2.0" in (project / ".copier-answers.yml").read_text(), "the recorded template version moves forward"))
        structure = run(script(project, "structure"), project)
        results.append(expect("merge conflict marker" not in structure.stdout, "no merge conflict markers after the update", structure.stdout))
        rejects = [str(p) for p in project.rglob("*.rej")]
        results.append(expect(not rejects, "no rejected hunks left behind", "\n".join(rejects)))

        if stack is PYTHON:
            lost = must(["git", "diff", "--name-only", "--diff-filter=D", "HEAD~1", "HEAD", "--", "backend/app", "frontend/src"], project)
            results.append(expect(not lost, "no app file is deleted, even from before the template asked about the backend", lost))
            results.append(expect(not (project / NOTES_FRONTEND).exists(), "a sample the project deleted stays deleted"))
            results.append(expect(leaving.is_file() and "mine" in leaving.read_text(), "a changed app file stays when the template removes it"))
            results.append(expect(not (project / "frontend/src/lib/arriving.ts").exists(), "a new app file does not appear by itself"))

            news = run(["make", "template-news"], project)
            said = news.stdout + news.stderr
            results.append(expect(news.returncode == 0 and "v0.1.0" in said and "v0.2.0" in said, "make template-news names both versions", said))
            results.append(expect("frontend/src/lib/arriving.ts" in said, "make template-news lists a new app file", said))
            results.append(expect(str(entry) in said, "make template-news lists an app file the template changed", said))
            results.append(expect("frontend/src/lib/leaving.ts" in said, "make template-news lists an app file the template removed", said))
            results.append(expect("notes" not in said, "make template-news is silent about what the project deleted", said))
            results.append(expect((project / ".verify/template/new/frontend/src/lib/arriving.ts").is_file(), "make template-news keeps the new version to copy from"))
            results.append(expect(not run(["git", "status", "--porcelain"], project).stdout, "make template-news changes nothing in the project"))

            (source / "lib" / "arriving.ts").write_text("export const arriving = 2\n")
            release(template, "v0.3.0")
            again = update_from_template(project)
            kept = not (project / NOTES_FRONTEND).exists() and leaving.is_file() and not (project / "frontend/src/lib/arriving.ts").exists()
            results.append(expect(again.returncode == 0 and kept, "the next update leaves the app alone too", again.stdout + again.stderr))
            news = run(["make", "template-news", "from=v0.1.0"], project)
            results.append(expect("v0.1.0" in news.stdout and "v0.3.0" in news.stdout, "make template-news from=<version> compares with that version", news.stdout + news.stderr))
    print(f"\n{sum(results)} of {len(results)} update behaviours confirmed")
    return 0 if all(results) else 1


def own_environment(project: Path) -> dict[str, str]:
    must(script(project, "environment"), project, {"DATABASE_URL": ""})
    return dict(line.split("=", 1) for line in (project / ".env").read_text().splitlines())


def command_isolation(args: argparse.Namespace) -> int:
    results = []
    with tempfile.TemporaryDirectory() as scratch:
        first, second = Path(scratch) / "one" / "my-app", Path(scratch) / "two" / "my-app"
        for project in (first, second):
            copier_copy(REPO, project, backend=args.backend)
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
        server = (RUST if args.backend == "rust" else PYTHON).database_url
        must(script(second, "environment"), second, {"DATABASE_URL": server})
        results.append(expect(f"DATABASE_URL={server}\n" in (second / ".env").read_text(), "a DATABASE_URL set by the user is remembered"))
    print(f"\n{sum(results)} of {len(results)} isolation behaviours confirmed")
    return 0 if all(results) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Self-tests for the overflowstack template.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, handler in (("generate", command_generate), ("green", command_green), ("canaries", command_canaries), ("hooks", command_hooks), ("cache", command_cache), ("design", command_design), ("looks", command_looks), ("screens", command_screens), ("freezes", command_freezes), ("gates", command_gates), ("features", command_features), ("baseline", command_baseline), ("refactor", command_refactor)):
        sub = commands.add_parser(name)
        sub.add_argument("project")
        sub.set_defaults(handler=handler)
        if name == "generate":
            sub.add_argument("--backend", default="python", choices=["python", "rust"])
            sub.add_argument("--proofs", action="store_true")
        if name == "refactor":
            sub.add_argument("--quick", action="store_true", help="Leave out the parts that need a browser and a database.")
        if name == "green":
            sub.add_argument("--target", default="verify")
        if name == "canaries":
            sub.add_argument("--only", default="")
            sub.add_argument("--proofs", action="store_true")
            sub.add_argument("--evidence", default="")
    for name, handler in (("update", command_update), ("isolation", command_isolation)):
        sub = commands.add_parser(name)
        sub.add_argument("--backend", default="python", choices=["python", "rust"])
        sub.set_defaults(handler=handler)
    args = parser.parse_args()
    return int(args.handler(args))


if __name__ == "__main__":
    sys.exit(main())
