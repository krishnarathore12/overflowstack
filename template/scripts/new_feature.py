from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

from design import BUILD_IT_FIRST, NOT_APPROVED, DesignSettingError, design_state

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_PLURAL = "notes"
SAMPLE_SINGULAR = "note"
SOURCES = (
    Path("backend/app/features") / SAMPLE_PLURAL,
    Path("frontend/src/features") / SAMPLE_PLURAL,
    Path("frontend/src/routes") / f"{SAMPLE_PLURAL}.tsx",
    Path("frontend/e2e") / f"{SAMPLE_PLURAL}.spec.ts",
)
SKIPPED = {"__pycache__", ".DS_Store"}
NEXT_STEPS = """
Created feature '{plural}' from the '{sample}' sample. Next:
  1. Edit backend/app/features/{plural}/models.py and schemas.py to describe the real data.
  2. make migration m="add {plural}"
  3. make api-types
  4. Link to /{plural} in the header, in frontend/src/routes/__root.tsx. The browser test fails until you do.
  5. make verify
"""
FORMATTERS = (
    ("backend", ["uv", "run", "--locked", "ruff", "format", "--quiet"]),
    ("frontend", ["pnpm", "exec", "prettier", "--write", "--log-level=silent"]),
)


def replacements(plural: str, singular: str) -> list[tuple[str, str]]:
    return [
        (SAMPLE_PLURAL.capitalize(), plural.capitalize()),
        (SAMPLE_PLURAL, plural),
        (SAMPLE_SINGULAR.capitalize(), singular.capitalize()),
        (SAMPLE_SINGULAR, singular),
    ]


def rename(text: str, pairs: list[tuple[str, str]]) -> str:
    slots = {f"\0{index}\0": new for index, (_, new) in enumerate(pairs)}
    for index, (old, _) in enumerate(pairs):
        text = text.replace(old, f"\0{index}\0")
    for slot, new in slots.items():
        text = text.replace(slot, new)
    return text


def copy(source: Path, pairs: list[tuple[str, str]]) -> list[Path]:
    files = [source] if source.is_file() else sorted(p for p in source.rglob("*") if p.is_file())
    written = []
    for path in files:
        if SKIPPED & set(path.parts):
            continue
        target = ROOT / rename(str(path.relative_to(ROOT)), pairs)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rename(path.read_text(), pairs))
        written.append(target)
    return written


def holds_files(folder: Path) -> bool:
    return any(p.is_file() and not SKIPPED & set(p.parts) for p in folder.rglob("*"))


def format_files(written: list[Path]) -> None:
    for folder, command in FORMATTERS:
        files = [str(path) for path in written if path.is_relative_to(ROOT / folder)]
        done = subprocess.run([*command, *files], cwd=ROOT / folder, check=False)
        if done.returncode != 0:
            print(f"Could not format the new {folder} files; run `make format`.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a feature on both sides from the sample feature.")
    parser.add_argument("name", help="Plural, lowercase, letters only: invoices")
    parser.add_argument("--singular", default="", help="Singular form when it is not the name minus 's'.")
    args = parser.parse_args()
    try:
        design = design_state()
    except DesignSettingError as problem:
        print(problem)
        return 1
    if design == NOT_APPROVED:
        print(f'No new features yet: the design system is not approved (app.json has "design": "none"). {BUILD_IT_FIRST}')
        return 1
    plural = args.name.strip()
    singular = args.singular.strip() or plural.removesuffix("s")
    if not re.fullmatch(r"[a-z]{3,40}", plural) or not re.fullmatch(r"[a-z]{2,40}", singular):
        print("Give a plural lowercase name made of letters, for example: make feature name=invoices")
        return 2
    if plural == singular:
        print(f"'{plural}' needs a singular form: make feature name={plural} singular=...")
        return 2
    pairs = replacements(plural, singular)
    targets = [ROOT / rename(str(source), pairs) for source in SOURCES]
    existing = [target for target in targets if target.is_file() or (target.is_dir() and holds_files(target))]
    if existing:
        print(f"Already exists: {', '.join(str(t.relative_to(ROOT)) for t in existing)}")
        return 1
    missing = [source for source in SOURCES if not (ROOT / source).exists()]
    if missing:
        print(f"The sample feature is gone ({', '.join(map(str, missing))}); copy an existing feature by hand.")
        return 1
    written = [path for source in SOURCES for path in copy(ROOT / source, pairs)]
    for path in written:
        print(f"  created {path.relative_to(ROOT)}")
    format_files(written)
    if subprocess.run(["pnpm", "--silent", "routes"], cwd=ROOT / "frontend", check=False).returncode != 0:
        print("Could not regenerate the route tree; run `make routes`.")
    print(NEXT_STEPS.format(plural=plural, sample=SAMPLE_PLURAL))
    return 0


if __name__ == "__main__":
    sys.exit(main())
