from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

from design import BUILD_IT_FIRST, NOT_APPROVED, DesignSettingError, design_state
from feature_names import NameProblem, Spelling, names_for, rename
from sample_files import SAMPLE_FOLDER, SOURCES, files_in

ROOT = Path(__file__).resolve().parent.parent
TYPESCRIPT = {".ts", ".tsx"}
NEXT_STEPS = """
Created feature '{plural}' from the sample. One of them is called '{singular}'. Next:
  1. make api-types
  2. Link to /{address} in the header, in frontend/src/routes/__root.tsx. The browser test fails until you do.
  3. Build the screen with made-up data and ask the user to approve it, as the build-feature skill says.
  4. Then edit backend/app/features/{plural}/models.py and schemas.py to describe the real data.
  5. make migration m="add {plural}", then make api-types
  6. make verify
"""
FORMATTERS = (
    ("backend", ["uv", "run", "--locked", "ruff", "format", "--quiet"]),
    ("frontend", ["pnpm", "exec", "prettier", "--write", "--log-level=silent"]),
)


PYTHON_IMPORT = re.compile(r"^from (app\.core[\w.]*) import", flags=re.MULTILINE)
TYPESCRIPT_IMPORT = re.compile(r"from '((?:@|\.\.)/[^']+)'")
NAMES_IMPORTED = re.compile(r"^import (?:type )?\{([^}]*)\} from '(@/components/[^']+)'", flags=re.MULTILINE)


def copy(source: Path, plural: Spelling, singular: Spelling) -> list[Path]:
    written = []
    for path in files_in(ROOT / SAMPLE_FOLDER / source):
        target = ROOT / rename(str(path.relative_to(ROOT / SAMPLE_FOLDER)), plural, singular)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rename(path.read_text(), plural, singular, typescript=path.suffix in TYPESCRIPT))
        written.append(target)
    return written


def imported_files(path: Path) -> dict[str, Path]:
    text = path.read_text()
    if path.suffix not in TYPESCRIPT:
        return {name: ROOT / "backend" / name.replace(".", "/") for name in PYTHON_IMPORT.findall(text)}
    source = ROOT / "frontend" / "src"
    return {name: source / name[2:] if name.startswith("@/") else path.parent / name for name in TYPESCRIPT_IMPORT.findall(text)}


def is_there(module: Path) -> bool:
    return module.exists() or any(module.with_name(module.name + ending).is_file() for ending in (".py", ".ts", ".tsx", ".d.ts"))


def names_not_there(path: Path) -> dict[str, list[str]]:
    absent: dict[str, list[str]] = {}
    for names, module in NAMES_IMPORTED.findall(path.read_text()):
        target = ROOT / "frontend" / "src" / f"{module[2:]}.tsx"
        if target.is_file():
            wanted = [name.strip().removeprefix("type ") for name in names.split(",") if name.strip()]
            there = target.read_text()
            missing = [name for name in wanted if not re.search(rf"\b{re.escape(name)}\b", there)]
            if missing:
                absent[module] = missing
    return absent


def say_what_is_gone(written: list[Path]) -> None:
    gone: dict[str, list[str]] = {}
    absent: dict[str, set[str]] = {}
    for path in written:
        for name, module in imported_files(path).items():
            if not is_there(module):
                gone.setdefault(name, []).append(str(path.relative_to(ROOT)))
        if path.suffix in TYPESCRIPT:
            for module, missing in names_not_there(path).items():
                absent.setdefault(module, set()).update(missing)
    for name, users in sorted(gone.items()):
        print(f"\nNOTE  the sample uses {name}, which this project no longer has. Use what replaced it in: {', '.join(users)}")
    for module, missing in sorted(absent.items()):
        print(f"\nNOTE  {module} has no {', '.join(sorted(missing))}, which the sample uses. `make template-news` shows the template's newer version of it: take the new parts over, then run `make check name=frontend-types`.")


def format_files(written: list[Path]) -> bool:
    formatted = True
    for folder, command in FORMATTERS:
        files = [str(path) for path in written if path.is_relative_to(ROOT / folder)]
        done = subprocess.run([*command, *files], cwd=ROOT / folder, check=False)
        if done.returncode != 0:
            print(f"Could not format the new {folder} files. Read the message above, fix it, then run `make format`.")
            formatted = False
    return formatted


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a feature on both sides from the sample feature.")
    parser.add_argument("name", help="Plural and lowercase, with _ between words: invoices, line_items")
    parser.add_argument("--singular", default="", help="Singular form, when the one it works out is wrong.")
    args = parser.parse_args()
    try:
        design = design_state()
    except DesignSettingError as problem:
        print(problem)
        return 1
    if design == NOT_APPROVED:
        print(f'No new features yet: the design system is not approved (app.json has "design": "none"). {BUILD_IT_FIRST}')
        return 1
    try:
        plural, singular = names_for(args.name.strip(), args.singular.strip())
    except NameProblem as problem:
        print(problem)
        return 2
    targets = [ROOT / rename(str(source), plural, singular) for source in SOURCES]
    existing = [target for target in targets if files_in(target)]
    if existing:
        print(f"Already exists: {', '.join(str(t.relative_to(ROOT)) for t in existing)}")
        return 1
    missing = [source for source in SOURCES if not files_in(ROOT / SAMPLE_FOLDER / source)]
    if missing:
        print(f"The sample is not complete: {', '.join(str(SAMPLE_FOLDER / source) for source in missing)} is missing. Run `uvx copier update`.")
        return 1
    written = [path for source in SOURCES for path in copy(source, plural, singular)]
    for path in written:
        print(f"  created {path.relative_to(ROOT)}")
    say_what_is_gone(written)
    ready = format_files(written)
    if subprocess.run(["pnpm", "--silent", "routes"], cwd=ROOT / "frontend", check=False).returncode != 0:
        print("Could not regenerate the route tree; run `make routes`.")
        ready = False
    if not ready:
        print(f"\nThe files for '{plural.snake}' are there, but they are not ready. Fix the problems above first.")
        return 1
    print(NEXT_STEPS.format(plural=plural.snake, singular=singular.prose, address=plural.kebab))
    return 0


if __name__ == "__main__":
    sys.exit(main())
