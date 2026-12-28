from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

from findings import Finding
from moves import moved_files
from readers import READERS, ToolError, named

ROOT = Path(__file__).resolve().parent.parent
NAME = "baseline.json"
BASELINE = ROOT / NAME
SHOWN_RULES = 3


class Key(NamedTuple):
    check: str
    path: str
    rule: str


Counts = Counter[Key]


class BaselineError(Exception):
    pass


def parse(text: str) -> tuple[str, Counts]:
    try:
        stored = json.loads(text)
        counts = Counter({
            Key(check, path, rule): int(number)
            for check, files in stored["checks"].items()
            for path, rules in files.items()
            for rule, number in rules.items()
        })
        return str(stored["template"]), counts
    except (ValueError, KeyError, AttributeError, TypeError) as broken:
        message = f"{NAME} cannot be read ({broken}). Restore it from git; `make baseline` writes it."
        raise BaselineError(message) from broken


def render(template: str, counts: Counts) -> str:
    checks: dict[str, dict[str, dict[str, int]]] = {}
    for key in sorted(key for key, number in counts.items() if number > 0):
        checks.setdefault(key.check, {}).setdefault(key.path, {})[key.rule] = counts[key]
    return json.dumps({"template": template, "checks": checks}, indent=2, ensure_ascii=False) + "\n"


def worse(now: Counts, allowed: Counts) -> dict[Key, tuple[int, int]]:
    return {key: (allowed[key], number) for key, number in sorted(now.items()) if number > allowed[key]}


def after_moves(counts: Counts, moves: dict[str, str]) -> Counts:
    moved: Counts = Counter()
    for key, number in counts.items():
        moved[key._replace(path=moves.get(key.path, key.path))] += number
    return moved


def count(check: str, findings: list[Finding]) -> Counts:
    return Counter(Key(check, finding.path, finding.rule) for finding in findings)


def problems(number: int) -> str:
    return f"{number} old problem" + ("" if number == 1 else "s")


def git(*args: str) -> str:
    done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)
    return done.stdout.strip() if done.returncode == 0 else ""


def template_version() -> str:
    path = ROOT / ".copier-answers.yml"
    found = re.search(r"^_commit:[ \t]*(.+?)[ \t]*$", path.read_text() if path.is_file() else "", flags=re.MULTILINE)
    return found.group(1).strip("'\"") if found else ""


def check(name: str, file: str) -> int:
    _, allowed = parse(BASELINE.read_text())
    findings = READERS[name](file)
    if file:
        findings = [finding for finding in findings if finding.path == named(ROOT, file)]
    over = worse(count(name, findings), allowed)
    for finding in findings:
        if Key(name, finding.path, finding.rule) in over:
            print(finding.shown())
    if not over:
        return 0
    print()
    for key, (before, now) in over.items():
        print(f"{key.path}: {now} of {key.rule}, and {NAME} allows {before}.")
    if any(before for before, _ in over.values()):
        print("The list above has the old ones too, because a count cannot tell which one is new.")
    print("If you only moved or renamed a file, run `make baseline`, and its old count moves with it.")
    return 1


def read_everything() -> dict[str, list[Finding]]:
    with ThreadPoolExecutor(max_workers=4) as pool:
        reading = {name: pool.submit(reader, "") for name, reader in READERS.items()}
        found, broken = {}, []
        for name, result in reading.items():
            try:
                found[name] = result.result()
            except ToolError as problem:
                broken.append(f"{name}: {problem}")
    if broken:
        message = "Nothing was written, because these checks could not be counted.\n\n" + "\n\n".join(broken)
        raise BaselineError(message)
    return found


def write(*, update: bool) -> int:
    old_text = BASELINE.read_text() if BASELINE.is_file() else ""
    version = template_version()
    since, allowed = parse(old_text) if old_text else ("", Counter())
    if update and old_text and since == version:
        print(f"The template is still at {version or 'an unknown version'}, so no new rules have arrived. Run `make baseline` without update=1.")
        return 1
    now: Counts = Counter()
    for name, findings in read_everything().items():
        now += count(name, findings)
    if not old_text:
        if not now:
            print("There are no old problems, so this project needs no baseline.")
            return 0
        BASELINE.write_text(render(version, now))
        print(f"Wrote {NAME}: {problems(now.total())} in {len({key.path for key in now})} files. From now on the number can only go down.")
        return 0
    written = git("log", "-1", "--format=%H", "--", NAME) or "HEAD"
    carried = after_moves(allowed, moved_files(ROOT, written))
    over = worse(now, carried)
    if over and not update:
        print(f"{NAME} was not changed, because these got worse. Fix them, then run this again:")
        print("\n".join(f"  {key.path}: {number} of {key.rule}, and {before} allowed" for key, (before, number) in over.items()))
        if since != version:
            print("The template changed since then. If these come from its new rules, run `make baseline update=1`.")
        return 1
    BASELINE.write_text(render(version, now))
    if over:
        print("Accepted with the new template. A person has to agree to these on the pull request:")
        print("\n".join(f"  {key.path}: {key.rule} {before} -> {number}" for key, (before, number) in over.items()))
    if not now:
        BASELINE.unlink()
        print(f"No old problems are left, so {NAME} is gone and every check is strict.")
        return 0
    print(f"{problems(now.total())} left in {len({key.path for key in now})} files. It was {allowed.total()}.")
    return 0


def area(path: str) -> str:
    parts = path.split("/")
    if "features" in parts[:-2]:
        return parts[parts.index("features") + 1]
    if "e2e" in parts[:-1]:
        return parts[-1].split(".")[0]
    return "/".join(parts[:3]) if len(parts) > 3 else "/".join(parts[:-1]) or path


def debt(name: str) -> int:
    if not BASELINE.is_file():
        print("There is no baseline, so there are no old problems.")
        return 0
    _, counts = parse(BASELINE.read_text())
    groups: dict[str, Counts] = {}
    for key, number in counts.items():
        group = key.path if name else area(key.path)
        if not name or area(key.path) == name:
            groups.setdefault(group, Counter())[key] += number
    if not groups:
        known = ", ".join(sorted({area(key.path) for key in counts}))
        print(f"No old problems in '{name}'. There are some in: {known}")
        return 1
    for group, keys in sorted(groups.items(), key=lambda item: (-item[1].total(), item[0])):
        rules: Counter[str] = Counter()
        for key, number in keys.items():
            rules[key.rule] += number
        common = ", ".join(f"{rule} {number}" for rule, number in rules.most_common(None if name else SHOWN_RULES))
        print(f"{keys.total():>6}  {group}  ({common}{'' if name or len(rules) <= SHOWN_RULES else ', ...'})")
    total = sum(keys.total() for keys in groups.values())
    print(f"\n{problems(total)}." + ("" if name else " One area: make debt name=<area>"))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Allow the problems a project already had, and no new ones.")
    commands = parser.add_subparsers(dest="command", required=True)
    checking = commands.add_parser("check")
    checking.add_argument("name", choices=sorted(READERS))
    checking.add_argument("file", nargs="?", default="")
    commands.add_parser("write").add_argument("--update", action="store_true")
    commands.add_parser("debt").add_argument("--name", default="")
    args = parser.parse_args()
    try:
        if args.command == "check":
            return check(args.name, args.file)
        return write(update=args.update) if args.command == "write" else debt(args.name)
    except (BaselineError, ToolError) as problem:
        print(problem)
        return 1


if __name__ == "__main__":
    sys.exit(main())
