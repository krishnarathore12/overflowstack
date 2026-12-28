from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

from sample_files import SAMPLE_PLURAL, SOURCES, files_in, left_in_the_app

ROOT = Path(__file__).resolve().parent.parent
FEATURES = ROOT / "frontend" / "src" / "features"
ROUTES = ROOT / "frontend" / "src" / "routes"
START_PAGE = ROUTES / "index.tsx"
HEADER = ROUTES / "__root.tsx"
SEARCHED = ("backend/app", "backend/tests", "frontend/src", "frontend/e2e")
GENERATED = ("frontend/src/routeTree.gen.ts", "frontend/src/lib/api/schema.d.ts")
USES = re.compile(r"features[./]notes\b|[\"'`]notes\.\w+[\"'`]")
MENTIONS = re.compile(r"features[./]notes\b|[\"'`/]notes\b|\bNotes?(?:Page|Create|Read)?\b")
HEADER_LINK = re.compile(r"\n[ \t]*<AppHeaderLink\s+to=\"/notes\"\s*>[^<]*</AppHeaderLink>")
START = "to: '/notes'"


class Refusal(Exception):
    pass


def run(*command: str, folder: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=folder, capture_output=True, text=True, check=False)


def must(what: str, *command: str) -> None:
    done = run(*command)
    if done.returncode != 0:
        print(done.stdout + done.stderr)
        message = f"Could not {what}. Notes is deleted, but this is not finished: fix the problem above, then run `{' '.join(command)}`."
        raise Refusal(message)


def address(feature: str) -> str:
    return feature.replace("_", "-")


def other_features() -> list[str]:
    folders = [path.name for path in FEATURES.iterdir() if path.is_dir() and path.name != SAMPLE_PLURAL]
    return sorted(name for name in folders if (ROUTES / f"{address(name)}.tsx").is_file())


def new_start(asked: str) -> str:
    others = other_features()
    if not others:
        message = "There is no other feature with a page yet, so the app would have nothing to open. Make the first real one with `make feature`."
        raise Refusal(message)
    if asked and asked not in others:
        message = f"There is no page for '{asked}'. There are: {', '.join(others)}."
        raise Refusal(message)
    if not asked and len(others) > 1:
        message = f"Say which page opens first: make remove-notes start={others[0]}. There are: {', '.join(others)}."
        raise Refusal(message)
    return asked or others[0]


def matching(pattern: re.Pattern[str]) -> list[str]:
    found = []
    for folder in SEARCHED:
        for path in files_in(ROOT / folder):
            name = path.relative_to(ROOT)
            if any(name.is_relative_to(source) for source in SOURCES) or str(name) in GENERATED:
                continue
            if path.suffix in {".py", ".ts", ".tsx"} and pattern.search(path.read_text()):
                found.append(str(name))
    return found


def require_nothing_lost() -> None:
    changed = run("git", "status", "--porcelain", "--", *map(str, SOURCES))
    if changed.returncode != 0 or changed.stdout.strip():
        print(changed.stdout + changed.stderr)
        message = "Notes has changes that are not committed, so they could not be brought back. Commit them first."
        raise Refusal(message)
    users = [name for name in matching(USES) if not name.startswith("frontend/src/routes/")]
    if users:
        message = f"Notes is still used in: {', '.join(users)}. Change that first."
        raise Refusal(message)


def require_no_waiting_migration() -> None:
    ready = run("make", "migrate")
    if ready.returncode != 0:
        print(ready.stdout + ready.stderr)
        message = "The database is needed, to write the migration that drops the table."
        raise Refusal(message)
    waiting = run("uv", "run", "--locked", "alembic", "check", folder=ROOT / "backend")
    if waiting.returncode != 0:
        print(waiting.stdout + waiting.stderr)
        message = 'The tables have other changes that are waiting for a migration. Run make migration m="..." for them first.'
        raise Refusal(message)


def delete_notes() -> None:
    for source in SOURCES:
        path = ROOT / source
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)
        print(f"  deleted {source}")


def point_the_app_at(start: str) -> list[str]:
    by_hand = []
    page = START_PAGE.read_text() if START_PAGE.is_file() else ""
    if START in page:
        START_PAGE.write_text(page.replace(START, f"to: '/{address(start)}'"))
        print(f"  the app now opens /{address(start)}")
    elif "/notes" in page:
        by_hand.append(f"{START_PAGE.relative_to(ROOT)}: open /{address(start)} instead of /notes")
    header = HEADER.read_text()
    HEADER.write_text(HEADER_LINK.sub("", header))
    if "/notes" in HEADER.read_text():
        by_hand.append(f"{HEADER.relative_to(ROOT)}: remove the link to /notes")
    return by_hand


def remove(asked: str) -> None:
    if not left_in_the_app(ROOT):
        message = "Notes is already gone."
        raise Refusal(message)
    start = new_start(asked)
    require_nothing_lost()
    require_no_waiting_migration()
    delete_notes()
    by_hand = point_the_app_at(start)
    must("update the list of pages", "make", "routes")
    must("write the migration that drops the table", "make", "migration", "m=remove notes")
    must("update the API types", "make", "api-types")
    print("  wrote a migration that drops the table 'notes'")
    by_hand.extend(f"{name}: still mentions Notes" for name in matching(MENTIONS))
    if by_hand:
        print("\nChange these by hand:")
        for line in by_hand:
            print(f"  {line}")
        print("In a project made before this command existed, copy the general tests in this list from a new project, unless you changed them.")
    print("\nNext: read the new migration, then run make verify. `make feature` still works: it copies from scripts/sample/.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Delete the sample feature, once the app has a real one.")
    parser.add_argument("--start", default="", help="The feature the app opens instead, such as invoices.")
    args = parser.parse_args()
    try:
        remove(args.start.strip().replace("-", "_"))
    except Refusal as problem:
        print(problem)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
