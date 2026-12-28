from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sample_files import is_from_the_sample, left_in_the_app

ROOT = Path(__file__).resolve().parent.parent
ANSWERS = ".copier-answers.yml"
KEPT = ROOT / ".verify" / "template"
OWNED = (
    "backend/app",
    "backend/tests",
    "backend/migrations",
    "frontend/src",
    "frontend/e2e",
    "frontend/public",
    "frontend/index.html",
    "frontend/.oxlintrc.json",
    "design",
    "Makefile",
    "compose.yml",
    ".env.example",
)
GENERATED = ("frontend/src/lib/api/schema.d.ts", "frontend/src/routeTree.gen.ts")
HEADINGS = (
    ("new", "New in the template. Your project does not have these:"),
    ("changed", "Changed in the template. Yours is different, and was left alone:"),
    ("removed", "No longer in the template. Yours was kept:"),
)


class NewsError(Exception):
    pass


def answer(text: str, name: str) -> str:
    found = re.search(rf"^{name}:[ \t]*(.+?)[ \t]*$", text, flags=re.MULTILINE)
    return found.group(1).strip("'\"") if found else ""


def git(*args: str) -> str:
    done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)
    return done.stdout if done.returncode == 0 else ""


def version_before(current: str) -> str:
    for commit in git("log", "--format=%H", "--", ANSWERS).split():
        version = answer(git("show", f"{commit}:{ANSWERS}"), "_commit")
        if version and version != current:
            return version
    message = "This project has only ever had one version of the template, so there is nothing to compare."
    raise NewsError(message)


def generate(answers: str, version: str, target: Path) -> None:
    questions = "".join(line for line in answers.splitlines(keepends=True) if not line.startswith(("_", "#")))
    data = target.with_suffix(".yml")
    data.write_text(questions or "{}\n")
    command = ["uvx", "copier", "copy", "--defaults", "--quiet", "--vcs-ref", version, "--data-file", str(data)]
    source = answer(answers, "_src_path")
    done = subprocess.run([*command, source, str(target)], cwd=ROOT, capture_output=True, text=True, check=False)
    if done.returncode != 0:
        message = f"Could not generate version {version} of the template from {source}:\n{done.stdout}{done.stderr}"
        raise NewsError(message)


def owned_files(folder: Path) -> dict[str, bytes]:
    files = [path for name in OWNED for path in (folder / name, *(folder / name).rglob("*")) if path.is_file()]
    return {name: path.read_bytes() for path in files if (name := str(path.relative_to(folder))) not in GENERATED}


def compare(old: dict[str, bytes], new: dict[str, bytes]) -> dict[str, list[str]]:
    news: dict[str, list[str]] = {name: [] for name, _ in HEADINGS}
    has_sample = bool(left_in_the_app(ROOT))
    for path in sorted({*old, *new}):
        mine = (ROOT / path).read_bytes() if (ROOT / path).is_file() else None
        if path not in new:
            if mine is not None:
                news["removed"].append(path)
        elif new[path] in (old.get(path), mine):
            continue
        elif mine is not None:
            news["changed"].append(path)
        elif path not in old and (has_sample or not is_from_the_sample(path)):
            news["new"].append(path)
    return news


def report(before: str, current: str, news: dict[str, list[str]]) -> None:
    print(f"The template went from {before} to {current}. This is what an update does not bring into your own files.")
    for name, heading in HEADINGS:
        if news[name]:
            print(f"\n{heading}")
            print("\n".join(f"  {path}" for path in news[name]))
    if not any(news.values()):
        print("\nNothing: your own files have all of it.")
        return
    folder = KEPT.relative_to(ROOT)
    print(
        f"\nBoth versions are in {folder}/old and {folder}/new. To see one change: "
        f"git diff --no-index {folder}/old/<file> {folder}/new/<file>\n"
        "New files often need a change in one of yours as well, such as main.py or main.tsx. "
        "Take only what the user wants, and run `make verify` after it."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="List what is new in the template for files that belong to the project.")
    parser.add_argument("--from", dest="before", default="", help="The version to compare with, instead of the one before the last update.")
    args = parser.parse_args()
    path = ROOT / ANSWERS
    answers = path.read_text() if path.is_file() else ""
    current = answer(answers, "_commit")
    if not current:
        print(f"{ANSWERS} does not name a version of the template, so there is nothing to compare.")
        return 1
    try:
        before = args.before or version_before(current)
        shutil.rmtree(KEPT, ignore_errors=True)
        KEPT.mkdir(parents=True)
        with ThreadPoolExecutor(max_workers=2) as pool:
            made = [pool.submit(generate, answers, version, KEPT / name) for name, version in (("old", before), ("new", current))]
            for each in made:
                each.result()
    except NewsError as problem:
        print(problem)
        return 1
    report(before, current, compare(owned_files(KEPT / "old"), owned_files(KEPT / "new")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
