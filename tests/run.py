from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from harness import REPO, copier_copy, generate, hook, make_stub, must, reset, run, script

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


def allowed_by_a_comment(project: Path) -> None:
    screen('<div className="flex font-bold shadow-lg" />')(project)
    append(STYLES, "\n/* .font-bold .shadow-lg */\n")(project)


OUR_OUTLINE = "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
PLANTED_OPENERS = {
    "PlantedSlide": """
function PlantedSlide() {
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button aria-haspopup="dialog" onClick={() => { setOpen(true) }}>Slide in</Button>
      {open && <div role="dialog" aria-label="Planted" className="fixed top-4 left-4 rounded-lg bg-popover p-4 transition-[translate] duration-(--motion-menu) starting:translate-y-8">Planted</div>}
    </>
  )
}
""",
    "PlantedMenu": """
function PlantedMenu() {
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button aria-haspopup="menu" onClick={() => { setOpen(true) }}>Push the page</Button>
      {open && <div role="menu" aria-label="Planted" className="h-40">Pushed</div>}
    </>
  )
}
""",
}


def planted_opener(name: str) -> Mutation:
    def mutate(project: Path) -> None:
        guide = COMPONENTS / "design-guide.tsx"
        append(guide, PLANTED_OPENERS[name])(project)
        replace(guide, "      <Colours />\n", f"      <{name} />\n      <Colours />\n")(project)

    return mutate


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
        replace(NOTE_FORM, '<Button type="submit" busy', '<Button type="submit" className="rounded-full" busy'),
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
    Canary("look that the list of forbidden classes did not know", "frontend-design", screen('<div className="p-2 mask-b-from-50% grayscale-50" />'), 'no-own-look] "mask-b-from-50% grayscale-50"'),
    Canary("class that is not a layout class", "frontend-design", screen('<div className="flex fancy-row" />'), 'no-own-look] "fancy-row"'),
    Canary("look allowed by a comment in the stylesheet", "frontend-design", allowed_by_a_comment, 'no-own-look] "font-bold shadow-lg"'),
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
        "pattern that is not shown inside a card",
        "frontend-design",
        replace(COMPONENTS / "design-guide.tsx", "      <InCard>\n        <Hint>Page 2 of 3</Hint>\n      </InCard>\n", ""),
        "hint.tsx: the design guide does not show it inside a card",
    ),
    Canary(
        "rows with a border, which are wrong only inside a card",
        "design-guide",
        replace(ROW_LIST, " in-data-[slot=card]:rounded-none in-data-[slot=card]:bg-transparent in-data-[slot=card]:shadow-none in-data-[slot=card]:ring-0", ""),
        "nested-cards: Card inside card",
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
        "control without a focus outline",
        "design-guide",
        replace(UI / "input.tsx", f"placeholder:text-muted-foreground {OUR_OUTLINE}", "placeholder:text-muted-foreground outline-none"),
        'show no outline when they have the keyboard focus',
    ),
    Canary("faint focus ring", "design-guide", replace(STYLES, "    --ring: oklch(0.55 0 0);\n", "    --ring: oklch(0.85 0 0);\n"), "light: ring on card is hard to see"),
    Canary("faint chart colour", "design-guide", replace(STYLES, "    --chart-3: oklch(0.44 0 0);\n", "    --chart-3: oklch(0.9 0 0);\n"), "light: chart-3 on background is hard to see"),
    Canary(
        "faint text colour",
        "design-guide",
        replace(STYLES, "    --muted-foreground: oklch(0.5 0 0);\n", "    --muted-foreground: oklch(0.75 0 0);\n"),
        "light: muted-foreground on card is hard to read",
    ),
    Canary("transition of everything", "frontend-design", replace(UI / "input.tsx", "transition-colors", "transition-all"), "`transition-all` animates every property"),
    Canary("time written by hand", "frontend-design", replace(ROW_LIST, "'group/row grid", "'group/row transition-colors duration-500 grid"), "`duration-500` is a time written by hand"),
    Canary("slide that less motion does not stop", "design-guide", planted_opener("PlantedSlide"), "moves or changes size when it opens, though less motion is asked for"),
    Canary("menu that pushes the page", "design-guide", planted_opener("PlantedMenu"), 'Something jumped while "Push the page" opened'),
    Canary("placeholder taller than the rows", "browser-tests", replace(ROW_LIST, "flex h-lh items-center", "flex h-10 items-center"), 'What comes below the list\\" jumped'),
    Canary(
        "button disabled while it saves",
        "frontend-design",
        replace(NOTE_FORM, "busy={createNote.isPending}", "disabled={createNote.isPending}"),
        "Use `busy={createNote.isPending}` instead",
    ),
    Canary("motion speeds removed from index.css", "ratchet", replace(STYLES, "    --motion-quick: 100ms;\n", ""), "no longer sets --motion-quick"),
    Canary(
        "default controls no longer match",
        "design-guide",
        replace(UI / "input.tsx", '"h-8 w-full', '"h-10 w-full'),
        "Tune the other components in src/components/ui to match",
    ),
]

CARD_IN_CARD = '<Card><CardContent>Outer<Card id="planted"><CardContent><h3>Planted</h3><p>Some more words in here</p></CardContent></Card></CardContent></Card>'


def plant_card_in_card(project: Path) -> None:
    replace(NOTES_PAGE, "      <NoteForm />\n", f"      {CARD_IN_CARD}\n      <NoteForm />\n")(project)
    prepend(NOTES_PAGE, "import { Card, CardContent } from '@/components/ui/card'\n")(project)


RING = "function Ring() {\n  return (\n    <svg width={92} height={92} viewBox=\"0 0 92 92\" aria-hidden>\n      <circle cx={46} cy={46} r={40} />\n    </svg>\n  )\n}\n"


def on_the_notes_page(markup: str, part: str = "") -> Mutation:
    def mutate(project: Path) -> None:
        replace(NOTES_PAGE, "      <NoteForm />\n", f"      {markup}\n      <NoteForm />\n")(project)
        used = "import { Button } from '@/components/ui/button'\n" if "<Button" in markup else ""
        prepend(NOTES_PAGE, used)(project)
        append(NOTES_PAGE, f"\n{part}" if part else "")(project)

    return mutate


def without_menus_in_the_guide_test(project: Path) -> None:
    path = project / "frontend/guide-test.ts"
    path.write_text(path.read_text().split("\nfor (const { size, theme, motion } of menusOpenIn)")[0])


SHARED_CANARIES = [
    Canary(
        "card inside a card, named by its place on the page",
        "browser-tests",
        plant_card_in_card,
        "nested-cards: Card inside card, at #planted",
    ),
    Canary(
        "card inside a card in the guide",
        "design-guide",
        replace(COMPONENTS / "design-guide.tsx", '    <Section title="Card">\n', f'    <Section title="Card">\n      {CARD_IN_CARD}\n'),
        "nested-cards: Card inside card, at #planted",
    ),
    Canary(
        "ring that asks for 92 pixels, squashed by the button it is in",
        "browser-tests",
        on_the_notes_page('<Button variant="ghost"><Ring /></Button>', RING),
        "drawing-shrunk: a drawing asks for 92 by 92 pixels and is shown at 16 by 16",
    ),
    Canary(
        "text that runs out of a narrow column",
        "browser-tests",
        on_the_notes_page('<div className="flex gap-4"><p className="w-20 whitespace-nowrap">Cordelia Sky</p><p>2 nights</p></div>'),
        'text-runs-out: "Cordelia Sky" runs',
    ),
    Canary(
        "text cut off without an ellipsis",
        "browser-tests",
        on_the_notes_page('<p className="w-32 overflow-hidden whitespace-nowrap">Sails from Mumbai to Goa on 8 January</p>'),
        'text-cut-off: "Sails from Mumbai to Goa on 8 January" is cut off',
    ),
    Canary(
        "text on top of other text",
        "browser-tests",
        on_the_notes_page('<div><p>Sails on 8 January</p><p className="-mt-5">Two nights in Goa</p></div>'),
        'text-on-text: "Two nights in Goa" lies on top of "Sails on 8 January"',
    ),
    Canary(
        "icon taken past the icons file",
        "frontend-design",
        replace(NOTES_EMPTY, "from '@/components/icons'", "from 'lucide-react'"),
        "Icons come from '@/components/icons'",
    ),
    Canary("stylesheet beside a screen", "frontend-design", create(NOTES_FRONTEND / "components/notes.css", ".row { color: red; }\n"), "styled outside the design system"),
    Canary("made-up data left behind a screen", "no-sample-data", create(NOTES_FRONTEND / "sample.ts", "export const notes = []\n"), "still feeds made-up data"),
    Canary(
        "button in the guide that says it opens something and does not",
        "design-guide",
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
        replace(ROW_LIST, 'data-slot="row"', 'data-slot="row" data-impeccable-ignore="side-tab"'),
        "design detector suppression",
    ),
    Canary("test of the design guide removed", "ratchet", without_menus_in_the_guide_test, "fewer tests than on the base branch: frontend/guide-test.ts"),
    Canary("suppression in the design scan itself", "ratchet", append("frontend/design-scan.ts", "\n// eslint-disable-line\n"), "lint disable comment"),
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
    Canary("one-off size", "frontend-design", replace(ROW_LIST, "py-(--row-space)", "py-[13px]"), "no-arbitrary-sizes"),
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
        replace(ROW_LIST, 'className="max-w-prose px-4 py-(--row-space) tabular-nums wrap-anywhere in-data-[slot=card]:px-0"', 'className="rounded-lg border-l-4 border-primary p-3"'),
        "side-tab",
    ),
    Canary(
        "clickable element that is not a button",
        "frontend-lint",
        replace(ROW_LIST, 'data-slot="row"', 'data-slot="row" onClick={() => undefined}'),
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
        replace(NOTES_E2E, "import { expect, type Page } from '@playwright/test'\n\nimport { test } from '../browser-test.ts'\n", "import { expect, type Page, test } from '@playwright/test'\n\n"),
        "'test' import from '@playwright/test'",
    ),
    Canary(
        "feature missing from the header",
        "browser-tests",
        replace("frontend/src/routes/__root.tsx", ">Notes</AppHeaderLink>", ">Home</AppHeaderLink>"),
        "can be opened from the header",
    ),
    Canary("long title runs off the screen", "browser-tests", replace(ROW_LIST, " wrap-anywhere", ""), "text-overflow"),
    Canary(
        "list reloads at once after a removal, so Undo vanishes",
        "frontend-tests",
        replace(NOTES_FRONTEND / "hooks.ts", "refetchType: 'none'", "refetchType: 'active'"),
        "a removed note leaves its row with Undo",
    ),
    *DESIGN_SYSTEM_CANARIES,
]

PYTHON_CANARIES = [
    Canary("backend type error", "backend-types", append(SERVICE, '\n\ndef broken() -> int:\n    return "text"\n'), "error"),
    Canary(
        "removed notes still listed",
        "backend-tests",
        replace(SERVICE, "select(Note).where(Note.removed_at.is_(None))", "select(Note)"),
        "test_removed_notes_are_not_counted_in_the_pages",
    ),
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
CANARIES = [*SHARED_CANARIES, *PYTHON_CANARIES]


def project_path(args: argparse.Namespace) -> Path:
    return Path(args.project).resolve()


def command_generate(args: argparse.Namespace) -> int:
    project = generate(project_path(args))
    for name in ("add-check", "build-feature", "design-system", "design-taste", "product-ux", "refactor", "review-ui"):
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
    wanted = [c for c in CANARIES if not args.only or args.only in c.name or args.only == c.check]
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
    stack = PYTHON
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
        (ROW_LIST, 'className="max-w-prose px-4 py-(--row-space) tabular-nums wrap-anywhere in-data-[slot=card]:px-0"', 'className="rounded-lg border-l-4 p-3"', "side-tab"),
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


ASKED_FIRST = ("Bash(*make accept*)", "Bash(*scripts/accept*)", "Bash(*accepted.json*)", "Edit(/accepted.json)", "Write(/accepted.json)")


def make_with_diff_check(folder: Path) -> Path:
    folder.mkdir(parents=True)
    make = folder / "make"
    make.write_text(f'#!/bin/bash\n[[ " $* " == *" verify-fast "* ]] || exit 0\nexec "{sys.executable}" scripts/ratchet.py\n')
    scanner = folder / "gitleaks"
    scanner.write_text("#!/bin/bash\nexit 0\n")
    for tool in (make, scanner):
        tool.chmod(0o755)
    return folder


def exceptions(project: Path, work: Path, scratch: Path) -> list[bool]:
    results = []
    tools = make_with_diff_check(scratch / "diff-check-tools")
    first, second = (NOTES_BACKEND / f"tests/test_{name}.py" for name in ("schemas", "models"))
    file = work / "accepted.json"
    must(["git", "switch", "-q", "-c", "exceptions", "main"], work)

    def attempt() -> subprocess.CompletedProcess[str]:
        must(["git", "add", "-A"], work)
        return run(["git", "commit", "-m", "change"], work, {"PATH": f"{tools}:{os.environ['PATH']}"})

    def accept(rule: str, where: Path | str, reason: str = "The owner said that it can go") -> subprocess.CompletedProcess[str]:
        return run(["make", "accept", f"rule={rule}", f"where={where}", f"reason={reason}"], work)

    def by_hand(rule: str, where: Path | str, **more: object) -> None:
        file.write_text(json.dumps([{"rule": rule, "where": str(where), **more, "reason": "Written by hand", "date": "2026-12-30"}]))

    (work / first).unlink()
    done = attempt()
    results.append(expect(done.returncode != 0 and f"make accept rule=test-file-deleted where={first}" in done.stdout + done.stderr, "accept: a deleted test is refused at commit, with the command that would record a yes", done.stdout + done.stderr))
    refused = [accept("test-file-deleted", first, ""), accept("test-file-deleted", second), accept("secret", "backend/.env")]
    results.append(expect(all(done.returncode != 0 for done in refused) and not file.exists() and "never accepted" in refused[2].stdout, "accept: no reason, a place where nothing is wrong, and a credential are refused", "".join(done.stdout for done in refused)))
    done = accept("test-file-deleted", first)
    results.append(expect(done.returncode == 0 and json.loads(file.read_text())[0]["where"] == str(first), "accept: one exception is written to accepted.json", done.stdout + done.stderr))
    done = attempt()
    results.append(expect(done.returncode == 0, "accept: the accepted deletion can be committed", done.stdout + done.stderr))
    (work / second).unlink()
    done = attempt()
    results.append(expect(done.returncode != 0 and f"test file deleted: {second}" in done.stdout + done.stderr and f"deleted: {first}" not in done.stdout + done.stderr, "accept: one more deletion is still refused", done.stdout + done.stderr))
    must(["git", "reset", "-q", "--hard"], work)

    append(SERVICE, "\nONE = 1  # noqa: E501\n")(work)
    done = accept("noqa-comment", SERVICE)
    allowed = run(script(work, "ratchet"), work)
    append(SERVICE, "\nTWO = 2  # noqa: E501\n")(work)
    after = run(script(work, "ratchet"), work)
    results.append(expect(done.returncode == 0 and allowed.returncode == 0 and after.returncode != 0 and "which is 2 now" in after.stdout, "accept: an exception for one suppression does not allow a second one in the same file", allowed.stdout + after.stdout))
    must(["git", "reset", "-q", "--hard"], work)

    replace("frontend/package.json", '"vitest run"', '"vitest run -u"')(work)
    done = accept("snapshot-flag", "frontend/package.json")
    allowed = run(script(work, "ratchet"), work)
    replace("frontend/package.json", '"vitest run --coverage"', '"vitest run -u --coverage"')(work)
    after = run(script(work, "ratchet"), work)
    results.append(expect(done.returncode == 0 and allowed.returncode == 0 and after.returncode != 0, "accept: nor does an exception for one snapshot flag allow a second one", done.stdout + allowed.stdout + after.stdout))
    must(["git", "reset", "-q", "--hard"], work)

    edit_old_migration(work)
    new_migration('op.drop_column("notes", "title")')(work)
    old = first_migration(work).relative_to(work)
    new = old.parent / "29990101_0002_dddddddddddd_next.py"
    asked = [accept("old-migration-changed", old), accept("data-deleted", new)]
    outcomes = []
    for rule, where, says in (("old-migration-changed", old, "was changed"), ("data-deleted", new, "deletes stored data")):
        by_hand(rule, where)
        done = run(script(work, "ratchet"), work)
        outcomes.append(done.returncode != 0 and says in done.stdout and f"accepted.json has an exception for {rule}" in done.stdout)
    results.append(expect(all(done.returncode != 0 for done in asked) and all(outcomes), "accept: an edited migration and lost data are refused, and an entry written by hand does not help", "".join(done.stdout for done in asked) + done.stdout))
    must(["git", "reset", "-q", "--hard"], work)
    must(["git", "clean", "-fdq"], work)

    change = scratch / "accepted"
    must(["git", "worktree", "add", "-q", "--detach", str(change), "main"], work)
    main = scratch / "main"
    must(["git", "clone", "-q", "-b", "main", str(project), str(main)], REPO)
    (change / second).unlink()
    (change / "accepted.json").write_text(json.dumps([{"rule": "test-file-deleted", "where": str(second), "reason": "Written by hand", "date": "2026-12-30"}]))
    local = run(script(change, "ratchet"), change)
    done = judged_by_main(main, change, RATCHET_BASE=must(["git", "rev-parse", "main"], work).strip())
    labelled = judged_by_main(main, change, RATCHET_BASE=must(["git", "rev-parse", "main"], work).strip(), RATCHET_OVERRIDE="1")
    results.append(expect(local.returncode == 0 and "NOTE  new exceptions in accepted.json" in local.stdout and done.returncode != 0 and "FAIL  new exceptions in accepted.json" in done.stdout and "Written by hand" in done.stdout and labelled.returncode == 0, "accept: an entry that an agent wrote by hand is listed, and the pull request fails until a person adds the label", local.stdout + done.stdout))
    must(["git", "add", "-A"], change)
    must(["git", "commit", "-q", "--no-verify", "-m", "accepted"], change)
    merged = must(["git", "rev-parse", "HEAD"], change).strip()
    done = judged_by_main(main, change, RATCHET_BASE=merged)
    results.append(expect(done.returncode == 0 and "allow nothing now" in done.stdout, "accept: after the merge the exception needs no label, and excuses no later deletion", done.stdout))
    must(["git", "worktree", "remove", "--force", str(change)], work)

    old_guide = "frontend/e2e/design.spec.ts"
    outcomes = []
    stock = "for (const size of sizes) {\n  for (const theme of themes) {\n    test(`the design guide looks right on ${size.name} in ${theme}`, async ({\n      page,\n    }) => {\n      await expectCleanDesign(page)\n    })\n  }\n}\n"
    own = "\ntest('the design guide looks right on a phone with the menu closed', async ({ page }) => {\n  await expectCleanDesign(page)\n})\n"
    for spec in (stock, stock + own):
        create(old_guide, spec)(work)
        must(["git", "add", "-A"], work)
        must(["git", "commit", "-q", "--no-verify", "-m", "an older project"], work)
        (work / old_guide).unlink()
        outcomes.append(diff_check(work, "HEAD"))
    results.append(expect(outcomes[0].returncode == 0 and outcomes[1].returncode != 0, "the old copy of the guide's test may be deleted, but not with a test of the project's own in it", outcomes[0].stdout + outcomes[1].stdout))
    must(["git", "reset", "-q", "--hard"], work)

    by_hand("test-file-deleted", first)
    must(["git", "checkout", "-q", "main", "--", str(first)], work)
    done = run(script(work, "ratchet"), work)
    results.append(expect(done.returncode != 0 and "nothing there needs it" in done.stdout, "accept: an exception that matches nothing fails", done.stdout))
    file.write_text("[{}]\n")
    done = run(script(work, "ratchet"), work)
    results.append(expect(done.returncode != 0 and "has a rule, a where, a reason and a date" in done.stdout, "accept: a damaged accepted.json fails", done.stdout))
    must(["git", "reset", "-q", "--hard"], work)
    permissions = json.loads((work / ".claude/settings.json").read_text())["permissions"]
    results.append(expect(set(ASKED_FIRST) <= set(permissions["ask"]) and "Bash(*RATCHET_*)" in permissions["deny"], "accept: Claude Code asks before it runs make accept or edits accepted.json, and RATCHET_ stays blocked"))
    return results


def command_gates(args: argparse.Namespace) -> int:
    project = project_path(args)
    stack = PYTHON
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
        path = {"PATH": f"{tools}:{os.environ['PATH']}"}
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

        must(["git", "switch", "-q", "-f", "main"], work)
        results += exceptions(project, work, Path(scratch))

        change = Path(scratch) / "change"
        must(["git", "worktree", "add", "-q", "--detach", str(change), "main"], project)
        try:
            deleted = NOTES_BACKEND / "tests/test_schemas.py"
            diff_check = "scripts/ratchet.py"
            weaker = ("return 1 if findings and not overridden else 0", "return 0")
            done = judged_by_main(project, change)
            results.append(expect(done.returncode == 0, "diff check from main: an unchanged project passes", done.stdout + done.stderr))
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
            must(["git", "reset", "-q", "--hard"], change)
            replace(STYLES, "    --motion-quick: 100ms;\n", "    /* --motion-quick: 100ms; */\n")(change)
            done = judged_by_main(project, change)
            results.append(expect(done.returncode != 0 and "no longer sets --motion-quick" in done.stdout and "make accept rule=motion-checks-off" in done.stdout, "diff check from main: turning off the checks of motion by taking --motion-quick out of index.css fails", done.stdout + done.stderr))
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
        written = "".join(path.read_text() for path in (project / "backend").rglob(f"*/features/{name}/**/*") if path.suffix == ".py")
        results.append(expect(done.returncode == 0 and f"{model}Create" in written and "NOTE" not in done.stdout, f"make feature name={name} writes {model}Create", done.stdout + done.stderr))
        link = f'        <AppHeaderLink to="/{address}">{title}</AppHeaderLink>\n'
        replace("frontend/src/routes/__root.tsx", "      </AppHeader>\n", f"{link}      </AppHeader>\n")(project)
    must(["make", "migration", "m=add features"], project)
    must(["make", "api-types"], project)
    done = run(["make", "verify"], project)
    results.append(expect(done.returncode == 0, "both features pass every check with no edit but the header link", done.stdout[-5000:] + done.stderr))
    reset(project)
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


SAMPLE = Path("template/scripts/sample")
SAMPLE_PATHS = (NOTES_BACKEND, NOTES_FRONTEND, Path("frontend/src/routes/notes.tsx"), Path(NOTES_E2E))


def sample_texts(root: Path) -> dict[str, str]:
    found = [path for source in SAMPLE_PATHS for path in ([root / source] if (root / source).is_file() else (root / source).rglob("*"))]
    return {str(path.relative_to(root)): path.read_text() for path in found if path.is_file() and "__pycache__" not in path.parts and path.name != ".DS_Store"}


def command_sample(args: argparse.Namespace) -> int:
    app, kept = sample_texts(REPO / "template"), sample_texts(REPO / SAMPLE)
    if args.write:
        for source in SAMPLE_PATHS:
            target = REPO / SAMPLE / source
            shutil.rmtree(target) if target.is_dir() else target.unlink(missing_ok=True)
        for path, text in app.items():
            create(SAMPLE / path, text)(REPO)
        print(f"copied {len(app)} files to {SAMPLE}")
        return 0
    different = sorted(path for path in {*app, *kept} if app.get(path) != kept.get(path))
    same = expect(bool(app) and not different, "the sample that make feature copies is the same as Notes in the app", "\n".join([*different, "Run: tests/run.py sample --write"]))
    return 0 if same else 1


def add_feature(project: Path, name: str, title: str) -> None:
    must(["make", "feature", f"name={name}"], project)
    replace("frontend/src/routes/__root.tsx", "      </AppHeader>\n", f'        <AppHeaderLink to="/{name}">{title}</AppHeaderLink>\n      </AppHeader>\n')(project)
    must(["make", "migration", f"m=add {name}"], project)
    must(["make", "api-types"], project)


def commit(project: Path, message: str) -> str:
    must(["git", "add", "-A"], project)
    must(["git", "commit", "-q", "--no-verify", "-m", message], project)
    return must(["git", "rev-parse", "HEAD"], project).strip()


def diff_check(project: Path, base: str) -> subprocess.CompletedProcess[str]:
    return run(script(project, "ratchet"), project, {"RATCHET_BASE": base})


def command_remove(args: argparse.Namespace) -> int:
    project = project_path(args)
    reset(project)
    settings = dict(line.split("=", 1) for line in (project / ".env").read_text().splitlines() if "=" in line and not line.startswith("#"))
    address, _, own = (os.environ.get("DATABASE_URL") or settings["DATABASE_URL"]).rpartition("/")
    database = f"{own.partition('?')[0]}_without_notes"
    os.environ["DATABASE_URL"] = f"{address}/{database}"
    start = must(["git", "rev-parse", "HEAD"], project).strip()
    results = []

    def refused(says: str, label: str, *words: str) -> None:
        before = must(["git", "status", "--porcelain"], project)
        done = run(["make", "remove-notes", *words], project)
        untouched = before == must(["git", "status", "--porcelain"], project)
        results.append(expect(done.returncode != 0 and says in done.stdout and untouched, f"make remove-notes refuses {label}", done.stdout + done.stderr))

    try:
        must(["make", "design-approved", "stock=1"], project)
        refused("There is no other feature with a page yet", "while Notes is the only feature")
        add_feature(project, "invoices", "Invoices")
        commit(project, "invoices")
        refused("There is no page for 'refunds'", "a start page that does not exist", "start=refunds")
        append(NOTES_PAGE, "\nexport const CHANGED = 1\n")(project)
        refused("not committed", "while Notes has changes that would be lost")
        must(["git", "checkout", "-q", "."], project)
        append("frontend/src/features/invoices/index.ts", "export { NotesPage } from '@/features/notes'\n")(project)
        refused("Notes is still used in: frontend/src/features/invoices/index.ts", "while another feature uses Notes")
        must(["git", "checkout", "-q", "."], project)
        replace("backend/app/features/invoices/models.py", "    title: Mapped[str]", "    paid: Mapped[bool]\n    title: Mapped[str]")(project)
        refused("waiting for a migration", "while other changes to the tables have no migration")
        must(["git", "checkout", "-q", "."], project)
        base = must(["git", "rev-parse", "HEAD"], project).strip()

        done = run(["make", "remove-notes"], project)
        left = [path for path in SAMPLE_PATHS if (project / path).exists()]
        results.append(expect(done.returncode == 0 and not left and "Change these by hand" not in done.stdout, "make remove-notes deletes Notes and leaves nothing to do by hand", done.stdout + done.stderr))
        done = run(["make", "verify"], project, {"RATCHET_BASE": base})
        report = (project / ".verify/ratchet.txt").read_text()
        results.append(expect(done.returncode == 0, "every check passes without Notes", done.stdout[-5000:] + done.stderr))
        results.append(expect("NOTE  the sample feature was removed" in report, "the pull request summary says that Notes was removed", report))

        [dropped] = [path for path in (project / "backend/migrations/versions").glob("*.py") if "remove_notes" in path.name]
        original = dropped.read_text()
        dropped.write_text(original.replace('op.drop_table("notes")', 'op.drop_table("notes")\n    op.drop_table("invoices")', 1))
        done = diff_check(project, base)
        results.append(expect(done.returncode != 0 and "deletes stored data" in done.stdout, "a migration that drops more than Notes is still refused", done.stdout))
        dropped.write_text(original)
        must(["git", "checkout", base, "--", NOTES_E2E], project)
        done = diff_check(project, base)
        results.append(expect(done.returncode != 0 and "test file deleted" in done.stdout, "deleting the tests of Notes while part of it stays is still refused", done.stdout))
        must(["git", "rm", "-qf", NOTES_E2E], project)
        commit(project, "remove notes")

        add_feature(project, "orders", "Orders")
        done = run(["make", "verify"], project)
        results.append(expect(done.returncode == 0, "make feature still makes a feature that passes every check", done.stdout[-5000:] + done.stderr))
        done = run(["make", "remove-notes"], project)
        results.append(expect(done.returncode != 0 and "already gone" in done.stdout, "make remove-notes a second time says that it is gone", done.stdout))
        reset(project)

        (project / HINT).rename(project / COMPONENTS / "patterns/remark.tsx")
        done = run(["make", "feature", "name=refunds"], project)
        noted = re.search(r"NOTE  the sample uses @/components/patterns/hint, .*: (.+)", done.stdout)
        results.append(expect(noted is not None and "features/refunds/" in noted[1] and (project / "frontend/src/features/refunds/index.ts").is_file(), "make feature names a part the sample needs that the project no longer has", done.stdout + done.stderr))
        reset(project)
        replace(ROW_LIST, "RemovedRow(", "GoneRow(")(project)
        done = run(["make", "feature", "name=refunds"], project)
        results.append(expect("NOTE  @/components/patterns/row-list has no RemovedRow" in done.stdout, "make feature names a newer part that an older project does not have yet", done.stdout + done.stderr))
        reset(project)

        must(["git", "checkout", "-q", "-B", "real-notes", base], project)
        replace(NOTES_BACKEND / "models.py", "    title: Mapped[str]", "    owner: Mapped[str]\n    title: Mapped[str]")(project)
        real = commit(project, "notes became real")
        for path in SAMPLE_PATHS:
            must(["git", "rm", "-rqf", str(path)], project)
        create("backend/migrations/versions/29990101_0003_cccccccccccc_drop.py", original)(project)
        done = diff_check(project, real)
        results.append(expect(done.returncode != 0 and "test file deleted" in done.stdout and "deletes stored data" in done.stdout, "Notes that became a real feature cannot be deleted unseen", done.stdout))
    finally:
        reset(project)
        must(["git", "checkout", "-q", "-B", "main", start], project)
        reset(project)
        run(["uv", "run", "--locked", "python", "../scripts/db.py", "drop", database], project / "backend")
    print(f"\n{sum(results)} of {len(results)} behaviours of removing Notes confirmed")
    return 0 if all(results) else 1


def changed_files(project: Path) -> list[str]:
    return [line[3:] for line in must(["git", "status", "--porcelain", "--untracked-files=all"], project).splitlines()]


def app_settings(project: Path) -> dict[str, object]:
    return json.loads((project / "app.json").read_text())


def feature_made(project: Path) -> bool:
    backend = project / NOTES_BACKEND.parent / "invoices"
    return backend.is_dir() and (project / NOTES_FRONTEND.parent / "invoices").is_dir()


CREAM = ("    --background: oklch(0.965 0 0);\n", "    --background: oklch(0.975 0.015 85);\n")
GRADIENT_TEXT = ('className="font-medium"', 'className="font-medium bg-gradient-to-r from-primary to-muted bg-clip-text text-transparent"')


def guide_scan(project: Path, spec: str = "--guide") -> subprocess.CompletedProcess[str]:
    if spec != "--guide":
        must(["make", "check", "name=database"], project)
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

test('a form field and a card are as wide as a line of text', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 })
  await page.goto('/design')
  const row = page.getByText('Call the plumber about the kitchen sink')
  const field = page.locator('[data-slot=field]').first()
  await expect(field).toBeVisible()
  const wide = (await row.boundingBox())?.width ?? 0
  expect(wide).toBeGreaterThan(500)
  expect(wide).toBeLessThan(800)
  expect((await field.boundingBox())?.width).toBeCloseTo(wide, 0)
  const card = page.locator('[data-slot=card]').first()
  expect((await card.boundingBox())?.width).toBeCloseTo(wide, 0)
})
"""


OLD_GUIDE_SPEC = """import { expect } from '@playwright/test'

import { test } from '../browser-test.ts'

test('the design guide looks right on a phone in dark', async ({ page }) => {
  await page.goto('/design')
  await expect(page.getByText('The copy from an older template ran')).toBeVisible()
})

test('the guide names the project', async ({ page }) => {
  await page.goto('/design')
  await expect(page).toHaveTitle('Canary App')
})
"""


def guide_runs_once(project: Path) -> list[bool]:
    must(["make", "check", "name=database"], project)
    done = run(["make", "check", "name=browser-tests,design-guide"], project)
    builds = re.findall(r"^ok +frontend-build ", done.stdout, flags=re.MULTILINE)
    results = [expect(done.returncode == 0 and len(builds) == 1, "the guide and the other browser tests run side by side on one build", done.stdout + done.stderr)]
    create("frontend/e2e/design.spec.ts", OLD_GUIDE_SPEC)(project)
    done = guide_scan(project, "e2e/design.spec.ts")
    results.append(expect(done.returncode == 0 and "1 passed" in done.stdout, "the copy of the guide's test in an older project does not run twice, and the project's own tests in it do", done.stdout + done.stderr))
    reset(project)
    added = run(["make", "component", f"name=dialog dropdown-menu select {' '.join(FITTED)}"], project, timeout=600)
    guide = COMPONENTS / "design-guide.tsx"
    prepend(guide, OVERLAY_IMPORTS + FITTED_IMPORTS)(project)
    replace(guide, "      <Hints />\n    </div>", f"      <Hints />\n{OVERLAYS}{FITTED_PARTS}    </div>")(project)
    replace(UI / "select.tsx", "text-sm whitespace-nowrap", "text-base md:text-sm whitespace-nowrap")(project)
    fitted = [f"src/components/ui/{name}.tsx:" for name in ("dialog", "dropdown-menu", "select", *FITTED)]
    said = added.stdout + added.stderr
    design = run(["make", "check", "name=frontend-design"], project)
    results.append(expect(added.returncode == 0 and all(line in said for line in fitted) and design.returncode == 0, "make component fits dialog, dropdown-menu, select, tooltip, tabs, switch, checkbox, accordion and progress to the outline and the speeds, and says what it changed", said + design.stdout))
    bar = (project / UI / "progress.tsx").read_text()
    results.append(expect("transition-[transform] duration-(--motion-panel) ease-(--ease-move)" in bar, "a progress bar glides to its new value, as what moves it is in its style and not in its classes", bar))
    done = guide_scan(project)
    pictures = project / "frontend/test-results/guide"
    opened = sorted((path.name, "dark" if "dark" in path.parent.name else "light") for path in pictures.glob("*/open-*.png"))
    wanted = [(f"open-{number}-{width}.png", theme) for number in (1, 2, 3) for width, theme in ((1280, "light"), (390, "dark"))]
    whole = {(path.name, "dark" if "dark" in path.parent.name else "light") for path in pictures.glob("*/screen-*.png")}
    results.append(expect(done.returncode == 0 and opened == sorted(wanted) and len(whole) == 4, "each menu opens on a desktop in light and on a phone in dark, and the whole guide is scanned in all four", done.stdout + done.stderr + str(opened)))
    reset(project)
    must(["pnpm", "install", "--frozen-lockfile", "--silent"], project / "frontend")
    return results


def exceptions_on_a_page(project: Path) -> list[bool]:
    guide = COMPONENTS / "design-guide.tsx"
    section = '    <Section title="Card">\n'
    plant_card = replace(guide, section, f"{section}      {CARD_IN_CARD}\n")
    plant_card(project)
    unknown = run(["make", "accept", "rule=nested-cards", "where=#planted", "reason=Approved in the drawing"], project)
    before = guide_scan(project)
    accepted = run(["make", "accept", "rule=nested-cards", "where=#planted", "reason=Approved in the drawing"], project)
    entry = json.loads((project / "accepted.json").read_text())[0] if accepted.returncode == 0 else {}
    after = guide_scan(project)
    results = [
        expect(unknown.returncode != 0 and before.returncode != 0 and "at #planted, on /design" in before.stdout and entry.get("page") == "/design" and after.returncode == 0, "a design problem that the user accepted passes, in its place on its page", before.stdout[-1500:] + accepted.stdout + after.stdout[-1500:]),
    ]
    replace(guide, section, f"{section}      {CARD_IN_CARD.replace('planted', 'second')}\n")(project)
    done = guide_scan(project)
    results.append(expect(done.returncode != 0 and "at #second" in done.stdout and "at #planted" not in done.stdout, "the same problem in a second place still fails", done.stdout[-2500:]))
    reset_file = must(["git", "show", f"HEAD:{guide}"], project)
    (project / guide).write_text(reset_file)
    clean = guide_scan(project)
    done = run(["make", "check", "name=accepted-exceptions"], project)
    results.append(expect(clean.returncode == 0 and done.returncode != 0 and "the page does not need it any more" in done.stdout, "an exception for a page that matches nothing fails", done.stdout))
    shutil.rmtree(project / "frontend/test-results/guide")
    done = run(["make", "check", "name=accepted-exceptions"], project)
    results.append(expect(done.returncode != 0 and "no test scanned that page" in done.stdout, "without results of the browser tests, nobody is told to delete an exception", done.stdout))
    reset(project)
    replace(guide, section, f"{section}      {CARD_IN_CARD.replace(' id=\"planted\"', '')}\n")(project)
    guide_scan(project)
    offered = run(["make", "accept"], project)
    where = re.search(r"rule=nested-cards where=(.+?) page=", offered.stdout)
    done = run(["make", "accept", "rule=nested-cards", f"where={shlex.split(where[1])[0] if where else ''}", "reason=Approved in the drawing"], project)
    results.append(expect(done.returncode != 0 and "Give that element an id" in done.stdout and not (project / "accepted.json").exists(), "a place without an id cannot be accepted, because the exception could move to something else", offered.stdout + done.stdout))
    reset(project)
    return results


def command_design(args: argparse.Namespace) -> int:
    project = project_path(args)
    reset(project)
    results = [*guide_runs_once(project), *exceptions_on_a_page(project)]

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
    cells = (project / UI / "table.tsx").read_text()
    results.append(expect("px-2 py-(--row-space) align-middle" in cells, "make component makes table cells follow the chosen row height", cells[-2500:]))
    create(NOTES_PAGE, TABLE_PAGE)(project)
    create("frontend/e2e/table.spec.ts", TABLE_SPEC)(project)
    done = guide_scan(project, "e2e/table.spec.ts")
    results.append(expect(done.returncode == 0, "a table with six columns fits a new project without widening the page, and a form field and a card are as wide as a line of text", done.stdout + done.stderr))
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
      motion: style.getPropertyValue('--motion-panel'),
      rows: style.getPropertyValue('--row-space'),
      font: getComputedStyle(document.body).fontFamily,
      dark: document.documentElement.classList.contains('dark'),
    }
  })
const focus = (page) => page.evaluate(() => window.dispatchEvent(new Event('focus')))
const send = (body, type = 'application/json', method = 'POST') =>
  fetch(`${address}@looks/shown`, { method, headers: { 'Content-Type': type, Connection: 'close' }, body }).then(({ status }) => status)

const first = await open()
seen.atFirst = await savedAs('Cobalt')
await choose(first, 'font', 'Mona Sans')
await choose(first, 'corners', 'Round')
await choose(first, 'motion', 'Lively')
await choose(first, 'rows', 'Compact')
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
const calmer = await browser.newContext({ reducedMotion: 'reduce' })
const asking = await calmer.newPage()
await asking.goto(`${address}design`)
await asking.getByLabel('Choose a look').waitFor()
seen.askingForLess = await look(asking)
await calmer.close()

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
MOTION_DRIVER = """import { chromium } from '@playwright/test'
import { createServer } from 'vite'

const server = await createServer({ logLevel: 'error' })
await server.listen()
const [address] = server.resolvedUrls.local
const browser = await chromium.launch()
const seen = {}
for (const reducedMotion of ['no-preference', 'reduce']) {
  const page = await browser.newPage({ reducedMotion })
  await page.goto(`${address}design`)
  await page.getByRole('heading', { name: 'Design system', level: 1 }).waitFor()
  seen[reducedMotion] = await page.evaluate(() => {
    const slide = document.createElement('div')
    slide.style.setProperty('--tw-enter-scale', '0.95')
    slide.style.setProperty('--tw-exit-translate-y', '8px')
    slide.style.transitionDuration = 'var(--motion-panel)'
    document.body.append(slide)
    const root = getComputedStyle(document.documentElement)
    const style = getComputedStyle(slide)
    return {
      panel: style.transitionDuration,
      move: root.getPropertyValue('--press-move').trim(),
      size: root.getPropertyValue('--press-size').trim(),
      zoom: style.getPropertyValue('--tw-enter-scale').trim(),
      slide: style.getPropertyValue('--tw-exit-translate-y').trim(),
    }
  })
  await page.close()
}
await browser.close()
await server.close()
process.stdout.write(`\n${JSON.stringify(seen)}\n`)
"""
LIVELY = {"panel": "0.4s", "move": "0px", "size": "0.97", "zoom": "0.95", "slide": "8px"}
CALM = {"panel": "0.25s", "move": "1px", "size": "1", "zoom": "0.95", "slide": "8px"}
STILL = {"panel": "0s", "move": "0px", "size": "1", "zoom": "1", "slide": "0"}


def motion_seen(project: Path) -> dict[str, dict[str, str]]:
    (project / "frontend/test-results").mkdir(exist_ok=True)
    (project / "frontend/test-results/motion.mjs").write_text(MOTION_DRIVER)
    done = run(["node", "test-results/motion.mjs"], project / "frontend", timeout=300)
    try:
        return json.loads(done.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return {"failed": {"output": done.stdout + done.stderr}}


def picked_again(project: Path, kept: Path, words: str) -> tuple[subprocess.CompletedProcess[str], str, dict[str, dict[str, str]]]:
    shutil.rmtree(project / LOOKS, ignore_errors=True)
    shutil.copytree(kept, project / LOOKS)
    done = run(["make", "looks", f"pick={words}"], project)
    return done, (project / STYLES).read_text(), motion_seen(project)


def top_root(css: str) -> dict[str, str]:
    return dict(COLOUR.findall(css.split("\n:root {", 1)[1].split("}", 1)[0]))


def tinted(project: Path, hue: int) -> dict[str, dict[str, str]]:
    css = (project / STYLES).read_text()
    light, dark = (dict(COLOUR.findall(css.split(f"\n{opener} {{", 1)[1].split("}", 1)[0])) for opener in (":root", ".dark"))
    return {
        mode: {name: GREY.sub(rf"oklch(\1 0.01 {hue})", value) for name, value in colours.items() if name in dark and "var(" not in value}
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
    chosen = {"colour": "Forest", "font": "Mona Sans", "corners": "Round", "motion": "Lively", "rows": "Compact", "light or dark": "Dark"}
    forest = offered["Forest"]["dark"]["primary"]
    results.append(expect(seen["atFirst"] == {"colour": "Cobalt", "font": "Geist", "corners": "Soft", "motion": "Calm", "rows": "Normal", "light or dark": "Light"}, "the bar saves what it shows before the user touches it", said))
    results.append(expect(seen["chosen"] == chosen and seen["look"]["primary"] == forest and seen["look"]["dark"] and "Mona Sans Variable" in seen["look"]["font"] and seen["look"]["motion"] == "400ms" and seen["look"]["rows"] == "6px", "the bar saves the colours, font, corners, motion, rows and mode that the page shows", said))
    results.append(expect(seen["askingForLess"]["motion"] == "0ms" and seen["askingForLess"]["rows"] == "6px", "with Lively in the bar, a computer that asks for less motion still sees none", said))
    results.append(expect(seen["newTab"] == seen["look"], "a new tab opens with the look that was chosen last", said))
    results.append(expect(seen["secondTab"]["colour"] == "Cobalt" and seen["backInFirst"] == chosen, "with two tabs, the one used last decides", said))
    results.append(expect(seen["refused"] == [400, 400, 400, 409, 405, 405] and seen["untouched"], "the dev server refuses choices that are not offered, out of date or not from the bar", said))
    results.append(expect("The choices have changed since" in seen["stale"] and "Nothing was changed." in seen["stale"], "pick=shown is refused when the palettes changed after the page showed them", said))
    results.append(expect(seen["afterReload"]["primary"] == changed["dark"]["primary"] and seen["afterReload"]["dark"], "an open page reloads to show the new palettes", said))
    css = (project / STYLES).read_text()
    light, dark = (dict(COLOUR.findall(css.split(f"\n{opener} {{", 1)[1].split("}", 1)[0])) for opener in (":root", ".dark"))
    written = light["primary"] == changed["light"]["primary"] and dark["primary"] == changed["dark"]["primary"] and light["radius"] == "1rem" and light["motion-panel"] == "400ms" and light["row-space"] == "6px" and "'Mona Sans Variable'" in css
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
    offer(project, {"Pale": {**cobalt, "dark": {**cobalt["dark"], "ring": "oklch(0.3 0.01 262)"}}})
    refused("a palette with a focus ring that is hard to see is refused", [], "Pale, dark: ring on popover is hard to see")
    main_only = {mode: {name: value for name, value in colours.items() if not FILLED_IN.match(name)} for mode, colours in cobalt.items()}
    offer(project, {"Dusk": {**main_only, "light": {**main_only["light"], "background": "oklch(0.8 0.01 262)"}}})
    refused("chart colours that would be hard to see are not filled in", [], "Dusk, light: chart-1, filled in from primary, on background is hard to see")
    offer(project, {"Shown": cobalt})
    refused("a palette cannot be called Shown", [], "Shown: pick another name")
    offer(project, {"Calm": cobalt})
    refused("a palette cannot share its name with a choice of motion", [], "Calm: pick another name, because it is also a choice of corners, motion or rows")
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
    groups = json.loads((bar / "groups.json").read_text())["groups"] if (bar / "groups.json").is_file() else {}
    results.append(expect(groups.get("motion") == ["Calm", "Lively", "Still"] and groups.get("rows") == ["Normal", "Compact"] and "Lively, Still" in done.stdout, "motion and row height are offered in the bar, starting from what the project has", json.dumps(groups) + done.stdout))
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
    refused("a pick that leaves out the motion and the row height is refused", ["pick=Cobalt, Mona Sans, Square"], "Also name the motion and the rows")
    refused("a motion that was not offered is refused", ["pick=Cobalt, Mona Sans, Square, Bouncy, Normal"], "'Bouncy' is not one of the choices")
    refused("two motions in one pick are refused", ["pick=Cobalt, Mona Sans, Square, Calm, Still, Normal"], "Calm and Still are both for motion")
    done = run(["make", "screen", "name=notes"], project)
    results.append(expect(done.returncode != 0 and "A look is still being chosen" in done.stdout and "No picture was saved" in done.stdout, "no picture of a screen is taken while the bar is up", done.stdout + done.stderr))
    kept_bar = project / "frontend/.looks-kept"
    shutil.copytree(project / LOOKS, kept_bar)
    done = run(["make", "looks", "pick=none"], project)
    results.append(expect(done.returncode == 0 and not (project / LOOKS).exists() and not [path for path in changed_files(project) if ".looks-kept" not in path], "make looks pick=none keeps the old look and removes the bar", done.stdout + done.stderr))
    kept_bar.rename(project / LOOKS)

    webfont = '@import url("https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap");\n'
    customised = (project / STYLES).read_text().replace("\n@custom-variant", webfont + "\n@custom-variant", 1)
    customised = customised.replace("    --primary: oklch(0.205 0 0);\n", "    /* --primary: #111; */\n    --primary: oklch(0.205 0 0);\n", 1)
    (project / STYLES).write_text(customised)
    kept_bar = Path(tempfile.mkdtemp()) / "looks"
    shutil.copytree(project / LOOKS, kept_bar)
    done = run(["make", "looks", "pick=Cobalt, Mona Sans, Square, Lively, Compact"], project)
    css = (project / STYLES).read_text()
    manifest = (project / "frontend/package.json").read_text()
    written = all(text in css for text in ("'Mona Sans Variable'", "--radius: 0.125rem;", f"--foreground: {cobalt['light']['foreground']};", f"--foreground: {cobalt['dark']['foreground']};"))
    results.append(expect(done.returncode == 0 and written and "mona-sans" in manifest and "geist" not in css + manifest, "make looks pick= writes the colours, font and corners and swaps the font package", done.stdout + done.stderr))
    root = top_root(css)
    lively = root.get("motion-panel") == "400ms" and root.get("press-size") == "0.97" and root.get("ease-move", "").startswith("linear(") and root.get("row-space") == "6px"
    results.append(expect(lively and "@media (prefers-reduced-motion: reduce) {" in css and "Still." in done.stdout, "a named pick writes the motion and the row height, and leaves the less-motion rules alone", done.stdout + css))
    seen = motion_seen(project)
    results.append(expect(seen.get("no-preference") == LIVELY and seen.get("reduce") == STILL, "with Lively written, a computer that asks for less motion gets no motion, no press and no slide", json.dumps(seen)))
    blocks = {mode: dict(COLOUR.findall(css.split(f"\n{opener} {{", 1)[1].split("}", 1)[0])) for mode, opener in (("light", ":root"), ("dark", ".dark"))}
    results.append(expect(bool(offered) and all(blocks[mode].get(name) == value for mode in ("light", "dark") for name, value in offered[mode].items()), "every colour of the palette is written, in light and in dark, with the ones that were filled in", css[:3000]))
    untouched = webfont in css and "/* --primary: #111; */" in css and f"\n    --primary: {cobalt['light']['primary']};" in css
    results.append(expect(untouched, "a web font address and a commented-out colour in index.css stay whole", css[:900]))
    (project / STYLES).write_text(css.replace(webfont, "").replace("    /* --primary: #111; */\n", ""))
    results.append(expect(not (project / LOOKS).exists(), "the bar and the other options are gone"))
    done = run(["make", "check", "name=frontend-design,frontend-format,frontend-types,frontend-unused"], project)
    results.append(expect(done.returncode == 0, "the project passes its design, format, type and unused-package checks with the new look", done.stdout + done.stderr))
    done = guide_scan(project)
    results.append(expect(done.returncode == 0, "the design guide passes the rendered scan with the new look, lively and compact", done.stdout + done.stderr))
    done, css, seen = picked_again(project, kept_bar, "Cobalt, Mona Sans, Square, Still, Normal")
    root = top_root(css)
    still = root.get("motion-panel") == "0ms" and root.get("row-space") == "12px" and "@media (prefers-reduced-motion: reduce), all {" in css
    results.append(expect(done.returncode == 0 and still and seen.get("no-preference") == STILL and seen.get("reduce") == STILL, "Still turns off motion, press and slides for everyone", done.stdout + css + json.dumps(seen)))
    done = run(["make", "check", "name=frontend-format"], project)
    results.append(expect(done.returncode == 0, "index.css is still formatted after Still", done.stdout + done.stderr))
    done, css, seen = picked_again(project, kept_bar, "Cobalt, Mona Sans, Square, Calm, Normal")
    root = top_root(css)
    calm = root.get("motion-panel") == "250ms" and root.get("press-move") == "1px" and ", all" not in css and "@media (prefers-reduced-motion: reduce) {" in css
    results.append(expect(done.returncode == 0 and calm and seen.get("no-preference") == CALM and seen.get("reduce") == STILL, "a later pick of Calm undoes Still", done.stdout + css + json.dumps(seen)))
    shutil.rmtree(kept_bar.parent, ignore_errors=True)
    reset(project)
    shutil.rmtree(project / LOOKS, ignore_errors=True)
    offer(project, {"Cobalt": cobalt})
    styles = (project / STYLES).read_text()
    (project / STYLES).write_text(styles.replace("    --motion-panel: 250ms;\n", "    --motion-panel: 300ms;\n", 1).replace("    --row-space: 12px;\n", "    --row-space: 8px;\n", 1))
    done = run(["make", "looks"], project)
    groups = json.loads((bar / "groups.json").read_text())["groups"] if (bar / "groups.json").is_file() else {}
    results.append(expect(done.returncode == 0 and groups.get("motion") == ["Current motion", "Calm", "Lively", "Still"] and groups.get("rows") == ["Current rows", "Normal", "Compact"], "a motion and a row height of the project's own are offered first, as Current", json.dumps(groups) + done.stdout))
    done = run(["make", "looks", "pick=Cobalt, Soft, Current motion, Current rows"], project)
    root = top_root((project / STYLES).read_text())
    results.append(expect(done.returncode == 0 and root.get("motion-panel") == "300ms" and root.get("row-space") == "8px", "picking Current keeps the project's own motion and row height", done.stdout + done.stderr))
    reset(project)
    offer(project, {"Cobalt": cobalt})
    older = [line for line in (project / STYLES).read_text().splitlines(keepends=True) if "--motion-quick:" not in line and "--row-space:" not in line]
    (project / STYLES).write_text("".join(older))
    done = run(["make", "looks"], project)
    groups = json.loads((bar / "groups.json").read_text())["groups"] if (bar / "groups.json").is_file() else {"failed": True}
    results.append(expect(done.returncode == 0 and "motion" not in groups and "rows" not in groups and "Motion:" not in done.stdout, "an older index.css, without --motion-quick and --row-space, is offered no motion and no row height", json.dumps(groups) + done.stdout))
    done = run(["make", "looks", "pick=Cobalt, Soft"], project)
    results.append(expect(done.returncode == 0 and "motion: not offered" in done.stdout and "rows: not offered" in done.stdout, "an older project can still pick a look", done.stdout + done.stderr))
    reset(project)
    shutil.rmtree(project / LOOKS, ignore_errors=True)
    must(["pnpm", "install", "--frozen-lockfile", "--silent"], project / "frontend")
    results += shown_look(project, {"Cobalt": cobalt, "Forest": forest}, tinted(project, 30))
    reset(project)
    must(["pnpm", "install", "--frozen-lockfile", "--silent"], project / "frontend")
    print(f"\n{sum(results)} of {len(results)} behaviours of make looks confirmed")
    return 0 if all(results) else 1


INVOICES = NOTES_FRONTEND.parent / "invoices"
INVOICE_SAMPLE = """import { ApiError } from '@/lib/api/client'

import type { Invoice, InvoicePage } from './schema'

const invoices: Invoice[] = ['Buy milk', 'a'.repeat(200)].map(
  (title, index) => ({
    id: index + 1,
    title,
    created_at: '2026-01-01T09:00:00Z',
  }),
)

globalThis.addEventListener('hashchange', () => {
  globalThis.location.reload()
})

export function listInvoices(): Promise<InvoicePage> {
  const state = globalThis.location.hash
  if (state === '#error') {
    const headers = { 'X-Request-ID': 'abc123' }
    return Promise.reject(
      new ApiError(new Response(null, { status: 500, headers })),
    )
  }
  const items = state === '#empty' ? [] : invoices
  return Promise.resolve({ items, pages: items.length > 0 ? 3 : 0 })
}
"""
NO_DATABASE = {"DATABASE_URL": "postgresql+psycopg://nobody@127.0.0.1:9/nothing"}
NOT_JUDGED = "No check can tell if a screen is good."


def saved_pictures(folder: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in sorted(folder.glob("*.png")) if path.read_bytes().startswith(b"\x89PNG")}


def draw(path: Path, size: int = 60, shade: int = 200, spot: int = 0) -> Path:
    rows = b"".join(b"\0" + bytes([shade + spot if x < 5 and y < 5 else shade for x in range(size) for _ in range(3)]) for y in range(size))
    parts = ((b"IHDR", size.to_bytes(4, "big") * 2 + bytes([8, 2, 0, 0, 0])), (b"IDAT", zlib.compress(rows)), (b"IEND", b""))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"".join(len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big") for kind, body in parts))
    return path


def tells_pictures_apart(project: Path) -> bool:
    with tempfile.TemporaryDirectory() as scratch:
        made = Path(scratch)
        first = draw(made / "one.png")
        others = [draw(made / "faint-spot.png", spot=2), draw(made / "clear-spot.png", spot=30), draw(made / "faint-page.png", shade=202), draw(made / "larger.png", size=61)]
        done = run(["node", "same-picture.ts", *(str(path) for other in others for path in (first, other))], project / "frontend")
    return expect(done.stdout == "[true,false,false,false]", "a faint flicker in one spot is the same picture; a clear spot, a faint change of the whole page and another size are not", done.stdout + done.stderr)


def pixels(path: Path) -> tuple[int, int, int, list[bytearray]]:
    data, at, header = b"", 8, b""
    file = path.read_bytes()
    while at < len(file):
        size, kind = int.from_bytes(file[at : at + 4], "big"), file[at + 4 : at + 8]
        body = file[at + 8 : at + 8 + size]
        header, data = (body, data) if kind == b"IHDR" else (header, data + body if kind == b"IDAT" else data)
        at += size + 12
    width, height, step = int.from_bytes(header[:4], "big"), int.from_bytes(header[4:8], "big"), 4 if header[9] == 6 else 3
    raw, rows, up = zlib.decompress(data), [], bytearray(width * step)
    for y in range(height):
        start = y * (width * step + 1)
        method, row = raw[start], bytearray(raw[start + 1 : start + 1 + width * step])
        for x in range(len(row)):
            left, corner = (row[x - step], up[x - step]) if x >= step else (0, 0)
            guess = left + up[x] - corner
            nearest = min((left, up[x], corner), key=lambda value: abs(guess - value))
            row[x] = (row[x] + (0, left, up[x], (left + up[x]) // 2, nearest)[method]) % 256
        rows.append(row)
        up = row
    return width, height, step, rows


def taken_since(project: Path, name: str) -> Path:
    test, _, picture = name.rpartition("--")
    return project / "frontend/test-results/pages" / f"{test}-chromium" / picture


def keep_both(old: Path, new: Path) -> None:
    if "RUNNER_TEMP" in os.environ:
        folder = Path(os.environ["RUNNER_TEMP"]) / "pictures-that-differ"
        folder.mkdir(exist_ok=True)
        for side, path in (("old", old), ("new", new)):
            shutil.copyfile(path, folder / f"{old.stem}-{side}.png")


def what_differs(kept: Path, newer: Callable[[str], Path]) -> str:
    said = ["", "Pictures that are not the same:"]
    for old in sorted(kept.glob("*.png")):
        new = newer(old.name)
        if not new.is_file() or new.read_bytes() == old.read_bytes():
            said += [] if new.is_file() else [f"{old.name}: not taken"]
            continue
        keep_both(old, new)
        (*size, step, first), (*other, other_step, second) = pixels(old), pixels(new)
        if (size, step) != (other, other_step):
            said.append(f"{old.name}: {size} and {other}")
            continue
        places = [(x // step, y, abs(one - two)) for y, (a, b) in enumerate(zip(first, second, strict=True)) if a != b for x, (one, two) in enumerate(zip(a, b, strict=True)) if one != two]
        if not places:
            continue
        across, down = [place[0] for place in places], [place[1] for place in places]
        said.append(f"{old.name}: {len(places)} values, by {max(place[2] for place in places)} at most, from {min(across)},{min(down)} to {max(across)},{max(down)}")
    return "\n".join(said)


def finished_page(project: Path) -> list[bool]:
    kept, drafts = project / "design/notes/approved", project / "frontend/test-results/screens/notes"
    done = run(["make", "screen-approved", "name=nothing"], project)
    results = [expect(done.returncode != 0 and "There are: app, notes" in done.stdout, "make screen-approved names the browser tests there are", done.stdout + done.stderr)]
    create("design/notes/data-desktop.png", "from an older version")(project)
    done = run(["make", "screen-approved", "name=notes"], project)
    approved = saved_pictures(kept)
    states = {name.partition("--")[0] for name in approved}
    widths = {re.sub(r".*-(\d+)\.png", r"\1", name) for name in approved}
    results.append(expect(done.returncode == 0 and len(states) == 5 and widths == {"1280", "390"} and len(approved) == 10 and not (project / "design/notes/data-desktop.png").exists(), "a finished page is approved from its browser test, without made-up data, in each state on a desktop and a phone", done.stdout + done.stderr + str(sorted(approved))))
    done = run(["make", "check", "name=browser-tests"], project)
    results.append(expect(done.returncode == 0 and NOT_JUDGED in done.stdout and "Changed since" not in done.stdout and "not compared" not in done.stdout, "a page that did not change since then is not named", done.stdout + what_differs(kept, lambda name: taken_since(project, name))))
    replace(PAGE_HEADER, "<h1>", '<h1 className="text-primary underline">')(project)
    done = run(["make", "check", "name=browser-tests"], project)
    results.append(expect(done.returncode == 0 and NOT_JUDGED in done.stdout and "Changed since you approved them: notes" in done.stdout, "make verify says which approved page changed, and does not fail", done.stdout))
    done = run(["make", "screen", "name=notes"], project)
    page = (drafts / "compare.html").read_text() if (drafts / "compare.html").is_file() else ""
    both = all(f'src="{side}/{name}"' in page and (drafts / side / name).is_file() for name in approved for side in ("approved", "now"))
    results.append(expect(done.returncode == 0 and "10 of 10 differ" in done.stdout and both and saved_pictures(kept) == approved, "make screen puts the new pictures beside the approved ones, and approves nothing", done.stdout + done.stderr))
    (kept / "made-with.txt").write_text("another computer\n")
    done = run(["make", "check", "name=browser-tests"], project)
    results.append(expect(done.returncode == 0 and "so not compared: notes" in done.stdout and "Changed since" not in done.stdout, "pictures from another computer are not compared, and it says so", done.stdout))
    replace(NOTES_E2E, "  await page.setViewportSize({ width: 390, height: 844 })\n", "")(project)
    done = run(["make", "screen-approved", "name=notes"], project)
    results.append(expect(done.returncode != 0 and "Show it on a desktop, 1280, and on a phone, 390" in done.stdout and saved_pictures(kept) == approved, "a page that its test never shows on a phone cannot be approved", done.stdout + done.stderr))
    reset(project)
    return [*results, tells_pictures_apart(project)]


def command_screens(args: argparse.Namespace) -> int:
    project = project_path(args)
    reset(project)
    results = finished_page(project)
    kept, drafts = project / "design/invoices/approved", project / "frontend/test-results/screens/invoices/now"

    must(["make", "design-approved", "stock=1"], project)
    must(["make", "feature", "name=invoices"], project)
    replace("frontend/src/routes/__root.tsx", "      </AppHeader>\n", '        <AppHeaderLink to="/invoices">Invoices</AppHeaderLink>\n      </AppHeader>\n')(project)
    must(["make", "api-types"], project)

    hooks = project / INVOICES / "hooks.ts"
    real = hooks.read_text()
    faked = replace_once(real, "import {\n  createInvoice,\n  listInvoices,\n  removeInvoice,\n  restoreInvoice,\n} from './api'\n", "import { createInvoice, removeInvoice, restoreInvoice } from './api'\nimport { listInvoices } from './sample'\n", hooks)
    hooks.write_text(replace_once(faked, "() => listInvoices(search)", "listInvoices", hooks))
    sample = project / INVOICES / "sample.ts"
    sample.write_text(INVOICE_SAMPLE)
    tests = project / INVOICES / "invoices.test.tsx"
    copied = tests.read_text()
    tests.write_text(
        "import { screen } from '@testing-library/react'\nimport { expect, test } from 'vitest'\n\nimport { renderPage } from '@/test/render'\n\n"
        "test('lists the invoices', async () => {\n  renderPage('/invoices')\n\n  expect(await screen.findByText('Buy milk')).toBeVisible()\n})\n"
    )
    create("design/invoices.design/one.html", "<p>A layout</p>\n")(project)
    create("design/invoices/brief.md", "# Invoices\n")(project)
    done = run(["make", "verify-fast"], project)
    results.append(expect(done.returncode == 0, "the quick checks pass with made-up data, so an agent can stop and ask", done.stdout + done.stderr))
    done = run(["make", "check", "name=no-sample-data"], project)
    results.append(expect(done.returncode != 0 and "still feeds made-up data" in done.stdout, "make verify fails while made-up data is left", done.stdout + done.stderr))
    done = run(["make", "screen", "name=invoices"], project, NO_DATABASE)
    shown = saved_pictures(drafts)
    states = {name.partition("--")[0] for name in shown}
    results.append(expect(done.returncode == 0 and len(shown) == 8 and len(states) == 4 and not kept.exists(), "make screen shows a page on made-up data without a database or an API, and approves nothing", done.stdout + done.stderr))
    done = run(["make", "screen-approved", "name=invoices"], project, NO_DATABASE)
    approved = saved_pictures(kept)
    results.append(expect(done.returncode == 0 and approved == shown, "make screen-approved keeps those pictures beside the brief", done.stdout + done.stderr))
    listed = changed_files(project)
    results.append(expect("design/invoices/brief.md" in listed and any(path.startswith("design/invoices/approved/") for path in listed) and not [path for path in listed if ".design/" in path], "git keeps the brief and the pictures and ignores the canvas", "\n".join(listed)))
    done = run(["make", "check", "name=ratchet"], project)
    report = (project / ".verify/ratchet.txt").read_text()
    results.append(expect(done.returncode == 0 and "pictures of approved screens changed" in report and "design/invoices/approved/" in report, "the pull request summary lists the approved pictures", report))
    sample.write_text(INVOICE_SAMPLE.replace("state === '#empty' ? [] : invoices", "invoices"))
    done = run(["make", "screen-approved", "name=invoices"], project, NO_DATABASE)
    results.append(expect(done.returncode != 0 and "the empty list looks right" in done.stdout and "No picture was saved" in done.stdout and saved_pictures(kept) == approved, "made-up data that ignores #empty is refused and the kept pictures stay", done.stdout + done.stderr))
    sample.write_text(INVOICE_SAMPLE)
    spec = project / "frontend/e2e/invoices.spec.ts"
    whole = spec.read_text()
    spec.write_text(re.sub(r"test\('(the empty list|a filter that matches nothing) looks right'", r"test('\1 is shown'", whole))
    done = run(["make", "screen-approved", "name=invoices"], project, NO_DATABASE)
    results.append(expect(done.returncode != 0 and "Only 2 tests named" in done.stdout and saved_pictures(kept) == approved, "a page on made-up data that leaves out a state cannot be approved", done.stdout + done.stderr))
    spec.write_text(whole)

    sample.unlink()
    hooks.write_text(real)
    tests.write_text(copied)
    must(["make", "migration", "m=add invoices"], project)
    done = run(["make", "verify"], project)
    results.append(expect(done.returncode == 0 and NOT_JUDGED in done.stdout and "Changed since" not in done.stdout, "every check passes once the screen uses the real API, and it still looks as it was approved", done.stdout[-5000:] + done.stderr + what_differs(kept, lambda name: taken_since(project, name))))
    reset(project)
    shutil.rmtree(project / "design/invoices.design", ignore_errors=True)
    print(f"\n{sum(results)} of {len(results)} screen-first behaviours confirmed")
    return 0 if all(results) else 1


OVERLAY_IMPORTS = """import { Dialog, DialogContent, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
"""
FITTED = ("tooltip", "tabs", "switch", "checkbox", "accordion", "progress")
FITTED_IMPORTS = """import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from '@/components/ui/accordion'
import { Checkbox } from '@/components/ui/checkbox'
import { Progress } from '@/components/ui/progress'
import { Switch } from '@/components/ui/switch'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'
"""
FITTED_PARTS = """      <Section title="Fitted">
        <Progress aria-label="Done" value={60} />
        <TooltipProvider>
          <Tooltip>
            <TooltipTrigger asChild>
              <Button variant="outline">Tip</Button>
            </TooltipTrigger>
            <TooltipContent>Shows a tip</TooltipContent>
          </Tooltip>
        </TooltipProvider>
        <Tabs defaultValue="one">
          <TabsList>
            <TabsTrigger value="one">One</TabsTrigger>
            <TabsTrigger value="two">Two</TabsTrigger>
          </TabsList>
          <TabsContent value="one">First tab</TabsContent>
          <TabsContent value="two">Second tab</TabsContent>
        </Tabs>
        <div className="flex items-center gap-2">
          <Switch id="fitted-switch" />
          <Label htmlFor="fitted-switch">Reminders</Label>
        </div>
        <div className="flex items-center gap-2">
          <Checkbox id="fitted-check" />
          <Label htmlFor="fitted-check">Paid</Label>
        </div>
        <Accordion type="single" collapsible>
          <AccordionItem value="a">
            <AccordionTrigger>Open a part</AccordionTrigger>
            <AccordionContent>It opens.</AccordionContent>
          </AccordionItem>
        </Accordion>
      </Section>
"""
OVERLAYS = """      <Section title="Dialog">
        <Dialog>
          <DialogTrigger>Remove</DialogTrigger>
          <DialogContent aria-describedby={undefined}>
            <DialogTitle>Remove this note?</DialogTitle>
          </DialogContent>
        </Dialog>
      </Section>
      <Section title="Dropdown menu">
        <DropdownMenu>
          <DropdownMenuTrigger>More</DropdownMenuTrigger>
          <DropdownMenuContent>
            <DropdownMenuItem>Rename</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </Section>
      <Section title="Select">
        <Select>
          <SelectTrigger aria-label="Doctor">
            <SelectValue placeholder="Choose" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="a">Dr Iyer</SelectItem>
          </SelectContent>
        </Select>
      </Section>
"""
DRAWN = '<main><div class="grid grid-cols-7 border-l-4 border-warning [&amp;_p]:mt-7 group/row"><p class="bg-red-500 bordr-l">Drawn</p></div></main>'
MEASURE_DRAWING = """import { chromium } from '@playwright/test'
import { pathToFileURL } from 'node:url'

const browser = await chromium.launch()
const page = await browser.newPage()
await page.goto(pathToFileURL(process.argv[2]).href)
const seen = await page.evaluate(async () => {
  await document.fonts.load('16px "Geist Variable"')
  const box = getComputedStyle(document.querySelector('main div'))
  return {
    border: box.borderLeftWidth,
    columns: box.gridTemplateColumns.split(' ').length,
    margin: getComputedStyle(document.querySelector('main p')).marginTop,
    font: [...document.fonts].some(({ status }) => status === 'loaded'),
  }
})
await browser.close()
process.stdout.write(JSON.stringify(seen))
"""


def command_canvas(args: argparse.Namespace) -> int:
    project = project_path(args)
    reset(project)
    design = project / "design/visits.design"
    shutil.rmtree(design, ignore_errors=True)
    results = []

    def canvas(name: str = "visits") -> subprocess.CompletedProcess[str]:
        return run(["make", "canvas", f"name={name}"], project)

    def drawings() -> dict[str, bytes]:
        return {str(path.relative_to(design)): path.read_bytes() for path in design.rglob("*") if path.suffix in (".html", ".json")}

    done = canvas("Visits page")
    results.append(expect(done.returncode != 0 and "Name the page in lowercase" in done.stdout and not list((project / "design").glob("*.design")), "a name that is not a feature name is refused", done.stdout + done.stderr))
    must(["make", "component", "name=dialog dropdown-menu select"], project)
    guide = COMPONENTS / "design-guide.tsx"
    prepend(guide, OVERLAY_IMPORTS)(project)
    replace(guide, "      <Hints />\n    </div>", f"      <Hints />\n{OVERLAYS}    </div>")(project)
    done = canvas()
    made = drawings() if design.is_dir() else {}
    screens = json.loads(made.get("design.json", b"{}")).get("screens", [])
    page = made.get("screen.html", b"").decode()
    results.append(expect(done.returncode == 0 and [screen["file"] for screen in screens] == ["screen.html"] and "Canary App" in page and 'href="styles.css"' in page and any(design.glob("*.woff2")), "make canvas makes one empty screen with the app's header, the stylesheet and the fonts", done.stdout + done.stderr))
    opened = {"parts/dialog-open.html": "Remove this note?", "parts/dropdown-menu-open.html": "Rename", "parts/select-open.html": "Dr Iyer"}
    results.append(expect("parts/button.html" in made and all(text in made.get(path, b"").decode() for path, text in opened.items()), "the parts of the design guide are saved, with the dialog, menu and select open", "\n".join(made)))
    results.append(expect(not [path for path in changed_files(project) if ".design/" in path], "git ignores the design", "\n".join(changed_files(project))))

    (design / "layout.html").write_text(re.sub(r"<main.*?</main>", lambda _: DRAWN, page, flags=re.DOTALL))
    screens.append({**screens[0], "id": "layout", "name": "Layout", "file": "layout.html", "x": 1400})
    (design / "design.json").write_text(json.dumps({"version": 1, "screens": screens}))
    before = drawings()
    done = canvas()
    results.append(expect(done.returncode == 0 and drawings() == before, "running it again changes no drawing, no part and no screen", done.stdout + done.stderr))
    create("frontend/test-results/measure.mjs", MEASURE_DRAWING)(project)
    seen = json.loads(must(["node", "test-results/measure.mjs", str(design / "layout.html")], project / "frontend"))
    results.append(expect(seen == {"border": "4px", "columns": 7, "margin": "28px", "font": True}, "classes the app has never used show up in the drawing, in the project's font", str(seen)))
    results.append(expect("have no style: bg-red-500, bordr-l\n" in done.stdout, "a colour outside the design system and a misspelled class are named", done.stdout))
    shutil.rmtree(design / "parts")
    done = canvas()
    results.append(expect(done.returncode == 0 and set(drawings()) == set(before) and drawings()["layout.html"] == before["layout.html"], "deleted parts are made again, and the drawings stay", done.stdout + done.stderr))
    (design / "styles.css").write_text("p { color: red }\n")
    done = canvas()
    results.append(expect(done.returncode != 0 and "was not written by this command" in done.stdout and (design / "styles.css").read_text() == "p { color: red }\n", "a stylesheet somebody else wrote is never replaced", done.stdout + done.stderr))
    shutil.rmtree(design)
    reset(project)
    print(f"\n{sum(results)} of {len(results)} behaviours of make canvas confirmed")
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
    reset(project)
    results = []
    mark, log, pictures = project / ".verify/froze-before", project / ".verify/browser-tests.log", project / "frontend/test-results/pages"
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


def command_cache(args: argparse.Namespace) -> int:
    project = project_path(args)
    stack = PYTHON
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
    wanted = [c for c in CANARIES if c.check in fast_checks]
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
        done = check(*CHECKS_WITH_BASELINE, "frontend-build", "browser-tests")
        record(done.returncode == 0, "with it, the ten checks pass, and so do the build and the browser tests", done)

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
        return run(script(project, "ratchet"), project, {"GITHUB_HEAD_REF": "", **extra})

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
            same = done.returncode == 0 and "0 of " in done.stdout
            done.stderr += "" if same else what_differs(before, lambda name: before.parent / "after" / name)
            record(same, "without a change in the page, no picture differs", done)
    finally:
        reset(project)
        must(["git", "switch", "-q", "main"], project)
        must(["git", "reset", "-q", "--hard", started_at], project)
        for branch in ("refactor/notes", "copy-change"):
            run(["git", "branch", "-q", "-D", branch], project)
    print(f"\n{sum(results)} of {len(results)} refactor behaviours confirmed")
    return 0 if all(results) else 1


def copy_template(target: Path) -> None:
    excluded = ["node_modules", ".venv", "__pycache__", ".verify", "dist", ".git", "*.tsbuildinfo", ".pytest_cache", ".mypy_cache", ".ruff_cache", "coverage", "test-results"]
    must(["rsync", "-a", "--delete", *[f"--exclude={name}" for name in excluded], f"{REPO}/", f"{target}/"], REPO)


def before_app_files_were_safe(template: Path) -> None:
    questions = template / "copier.yml"
    asked = re.sub(r"^backend:\n(?:[ \t]+.*\n)+", "", questions.read_text(), flags=re.MULTILINE)
    questions.write_text("".join(line for line in asked.splitlines(keepends=True) if "_copier_operation" not in line))
    shutil.rmtree(template / SAMPLE)


def release(template: Path, version: str) -> None:
    must(["git", "add", "-A"], template)
    must(["git", "commit", "-q", "--allow-empty", "-m", version], template)
    must(["git", "tag", version], template)


def older_look(source: Path) -> None:
    styles = source / "index.css"
    styles.write_text(re.sub(r"    --motion-quick: [^;]+;\n", "", styles.read_text()))
    field = source / "components/ui/input.tsx"
    field.write_text(field.read_text().replace("transition-colors", "transition-all duration-300"))


def motion_after_update(project: Path) -> list[bool]:
    design = ["node", "design-system.ts"]
    older = run(design, project / "frontend")
    styles = project / STYLES
    kept = styles.read_text()
    styles.write_text(kept.replace("    --motion-menu:", "    --motion-quick: 100ms;\n    --motion-menu:", 1))
    newer = run(design, project / "frontend")
    styles.write_text(kept)
    return [
        expect(older.returncode == 0, "an older look without --motion-quick passes the new checks of motion after the update", older.stdout + older.stderr),
        expect(newer.returncode != 0 and "`transition-all` animates every property" in newer.stdout and "`duration-300` is a time written by hand" in newer.stdout, "once index.css has --motion-quick, the same components are checked", newer.stdout + newer.stderr),
    ]


def update_from_template(project: Path) -> subprocess.CompletedProcess[str]:
    done = run(["uvx", "copier", "update", "--defaults"], project)
    must(["git", "add", "-A"], project)
    must(["git", "commit", "-q", "--no-verify", "--allow-empty", "-m", "updated"], project)
    return done


def command_update(args: argparse.Namespace) -> int:
    results = []
    with tempfile.TemporaryDirectory() as scratch:
        template = Path(scratch) / "template-repo"
        project = Path(scratch) / "project"
        copy_template(template)
        before_app_files_were_safe(template)
        source = template / "template" / "frontend" / "src"
        (source / "lib" / "leaving.ts").write_text("export const leaving = 1\n")
        older_look(source)
        must(["git", "init", "-q", "-b", "main"], template)
        release(template, "v0.1.0")

        copier_copy(template, project, name="Update Probe")
        must(["git", "init", "-q", "-b", "main"], project)
        must(["git", "add", "-A"], project)
        must(["git", "commit", "-q", "--no-verify", "-m", "generated"], project)
        answers = (project / ".copier-answers.yml").read_text()
        results.append(expect("v0.1.0" in answers, "the generated project records the template version", answers))

        makefile = project / "Makefile"
        makefile.write_text(makefile.read_text() + "\nhello: ## A project-owned command\n\t@echo hello\n")
        entry = Path("backend/app/main.py")
        mine = project / entry
        mine.write_text(mine.read_text() + "\nPROJECT_CHANGE\n")
        leaving = project / "frontend/src/lib/leaving.ts"
        leaving.write_text(leaving.read_text() + "export const mine = 2\n")
        for folder in (NOTES_BACKEND, NOTES_FRONTEND):
            shutil.rmtree(project / folder)
        for file in ("frontend/src/routes/notes.tsx", NOTES_E2E):
            (project / file).unlink()
        must(["git", "add", "-A"], project)
        must(["git", "commit", "-q", "--no-verify", "-m", "project changes"], project)

        copy_template(template)
        owned = template / "template/verify.mk"
        owned.write_text(owned.read_text() + "\nnew-in-v2: ## Added by the template\n\t@echo new\n")
        theirs = template / "template" / entry
        theirs.write_text(theirs.read_text() + "\nTEMPLATE_CHANGE\n")
        copied = template / SAMPLE / SERVICE
        copied.write_text(copied.read_text() + "\nBETTER_SAMPLE\n")
        (source / "lib" / "arriving.ts").write_text("export const arriving = 1\n")
        (source / "features/notes/components/note-arriving.tsx").write_text("export const arriving = 1\n")
        steps = template / "template/frontend/guide-test.ts"
        steps.write_text(steps.read_text() + "\nconst guideFix = true\n")
        release(template, "v0.2.0")

        updated = update_from_template(project)
        results.append(expect(updated.returncode == 0, "copier update runs", updated.stdout + updated.stderr))
        results.append(expect("new-in-v2" in (project / "verify.mk").read_text(), "a template-owned file receives the new rule"))
        results.append(expect("guideFix" in (project / "frontend/guide-test.ts").read_text(), "a change to the test of the design guide arrives"))
        results.append(expect("hello:" in makefile.read_text(), "the project-owned Makefile keeps its own command"))
        after = mine.read_text() if mine.is_file() else ""
        results.append(expect("PROJECT_CHANGE" in after and "TEMPLATE_CHANGE" not in after, "application code is left alone"))
        results.append(expect("BETTER_SAMPLE" in (project / "scripts/sample" / SERVICE).read_text(), "the sample that make feature copies is improved"))
        results.append(expect("v0.2.0" in (project / ".copier-answers.yml").read_text(), "the recorded template version moves forward"))
        structure = run(script(project, "structure"), project)
        results.append(expect("merge conflict marker" not in structure.stdout, "no merge conflict markers after the update", structure.stdout))
        results += motion_after_update(project)
        rejects = [str(p) for p in project.rglob("*.rej")]
        results.append(expect(not rejects, "no rejected hunks left behind", "\n".join(rejects)))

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

        answers_file = project / ".copier-answers.yml"
        answers_file.write_text(answers_file.read_text() + "backend: rust\n")
        must(["git", "add", "-A"], project)
        must(["git", "commit", "-q", "--no-verify", "-m", "a Rust project"], project)
        refused = run(["uvx", "copier", "update", "--defaults"], project)
        clean = not must(["git", "status", "--porcelain"], project)
        results.append(expect(refused.returncode != 0 and "The Rust backend was removed" in refused.stderr and clean, "a project with the Rust backend is not updated, and nothing in it changes", refused.stdout + refused.stderr))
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
        server = PYTHON.database_url
        must(script(second, "environment"), second, {"DATABASE_URL": server})
        results.append(expect(f"DATABASE_URL={server}\n" in (second / ".env").read_text(), "a DATABASE_URL set by the user is remembered"))
    print(f"\n{sum(results)} of {len(results)} isolation behaviours confirmed")
    return 0 if all(results) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Self-tests for the overflowstack template.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, handler in (("generate", command_generate), ("green", command_green), ("canaries", command_canaries), ("hooks", command_hooks), ("cache", command_cache), ("design", command_design), ("looks", command_looks), ("screens", command_screens), ("canvas", command_canvas), ("freezes", command_freezes), ("gates", command_gates), ("features", command_features), ("remove", command_remove), ("baseline", command_baseline), ("refactor", command_refactor)):
        sub = commands.add_parser(name)
        sub.add_argument("project")
        sub.set_defaults(handler=handler)
        if name == "refactor":
            sub.add_argument("--quick", action="store_true", help="Leave out the parts that need a browser and a database.")
        if name == "green":
            sub.add_argument("--target", default="verify")
        if name == "canaries":
            sub.add_argument("--only", default="")
            sub.add_argument("--evidence", default="")
    for name, handler in (("update", command_update), ("isolation", command_isolation), ("sample", command_sample)):
        sub = commands.add_parser(name)
        sub.set_defaults(handler=handler)
        if name == "sample":
            sub.add_argument("--write", action="store_true")
    args = parser.parse_args()
    return int(args.handler(args))


if __name__ == "__main__":
    sys.exit(main())
