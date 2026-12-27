from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from design import BUILD_IT_FIRST, NOT_APPROVED, DesignSettingError, design_state
from feature_names import NameProblem, Spelling, names_for, rename

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_PLURAL = "notes"
TYPESCRIPT = {".ts", ".tsx"}
SOURCES = (
    Path("backend/app/features") / SAMPLE_PLURAL,
    Path("frontend/src/features") / SAMPLE_PLURAL,
    Path("frontend/src/routes") / f"{SAMPLE_PLURAL}.tsx",
    Path("frontend/e2e") / f"{SAMPLE_PLURAL}.spec.ts",
)
SKIPPED = {"__pycache__", ".DS_Store"}
NEXT_STEPS = """
Created feature '{plural}' from the '{sample}' sample. One of them is called '{singular}'. Next:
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


def copy(source: Path, plural: Spelling, singular: Spelling) -> list[Path]:
    files = [source] if source.is_file() else sorted(p for p in source.rglob("*") if p.is_file())
    written = []
    for path in files:
        if SKIPPED & set(path.parts):
            continue
        target = ROOT / rename(str(path.relative_to(ROOT)), plural, singular)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rename(path.read_text(), plural, singular, typescript=path.suffix in TYPESCRIPT))
        written.append(target)
    return written


def holds_files(folder: Path) -> bool:
    return any(p.is_file() and not SKIPPED & set(p.parts) for p in folder.rglob("*"))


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
    existing = [target for target in targets if target.is_file() or (target.is_dir() and holds_files(target))]
    if existing:
        print(f"Already exists: {', '.join(str(t.relative_to(ROOT)) for t in existing)}")
        return 1
    missing = [source for source in SOURCES if not (ROOT / source).exists()]
    if missing:
        print(f"The sample feature is gone ({', '.join(map(str, missing))}); copy an existing feature by hand.")
        return 1
    written = [path for source in SOURCES for path in copy(ROOT / source, plural, singular)]
    for path in written:
        print(f"  created {path.relative_to(ROOT)}")
    ready = format_files(written)
    if subprocess.run(["pnpm", "--silent", "routes"], cwd=ROOT / "frontend", check=False).returncode != 0:
        print("Could not regenerate the route tree; run `make routes`.")
        ready = False
    if not ready:
        print(f"\nThe files for '{plural.snake}' are there, but they are not ready. Fix the problems above first.")
        return 1
    print(NEXT_STEPS.format(plural=plural.snake, singular=singular.prose, address=plural.kebab, sample=SAMPLE_PLURAL))
    return 0


if __name__ == "__main__":
    sys.exit(main())
