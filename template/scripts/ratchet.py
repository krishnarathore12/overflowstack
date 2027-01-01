from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

from accepted import NAME as ACCEPTED
from accepted import NEW_EXCEPTION, AcceptedError, Entry, Weakness, refusal
from accepted import parse as parse_accepted
from baseline import NAME as BASELINE
from baseline import BaselineError, after_moves, problems, worse
from baseline import parse as parse_baseline
from checks_in_tests import checks_per_test, compare
from moves import moved_files
from refactor_rules import RECORDED_PICTURES, refactor_findings
from sample_files import MODELS, SAMPLE_FOLDER, SAMPLE_PLURAL, is_from_the_sample, left_in_the_app

HOME = Path(__file__).resolve().parent.parent
ROOT = Path(os.environ.get("RATCHET_ROOT") or HOME).resolve()
REPORT = HOME / ".verify" / "ratchet.txt"
CODE_SUFFIXES = (".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")
NOT_COUNTED = (
    "scripts/*",
    ".claude/*",
    ".githooks/*",
    "frontend/src/components/ui/*",
    "frontend/src/lib/api/schema.d.ts",
    "frontend/src/routeTree.gen.ts",
)
SUPPRESSIONS = {
    "noqa comment": r"#\s*noqa\b",
    "ruff file-level ignore": r"#\s*ruff:\s*(noqa|ignore)\b",
    "type: ignore comment": r"#\s*type:\s*ignore\b",
    "coverage exclusion": r"#\s*pragma:\s*no cover\b|\b(istanbul|v8|c8) ignore\b",
    "lint disable comment": r"\b(oxlint|eslint)-disable\b",
    "TypeScript suppression": r"@ts-(ignore|expect-error|nocheck)\b",
    "ast-grep suppression": r"\bast-grep-ignore\b",
    "design detector suppression": r"\bimpeccable-disable|\bdata-impeccable-ignore\b",
}
SKIPS = {
    "skipped or expected-to-fail Python test": (
        r"pytest\.mark\.(skip|skipif|xfail)\b|pytest\.(skip|xfail|importorskip)\(|unittest\.skip"
    ),
    "skipped or narrowed TypeScript test": (
        r"\b(it|test|describe)\.(skip|only|todo|fixme|fails|skipIf|runIf)\b|\bx(it|describe|test)\("
    ),
}
SNAPSHOT_FLAGS = r"--update-snapshots|--snapshot-update|--inline-snapshot=|\bvitest\b[^\n]*\s(-u|--update)\b"
TEST_FILES = (
    "test_*.py",
    "*_test.py",
    "*.test.ts",
    "*.test.tsx",
    "*.spec.ts",
    "*.spec.tsx",
    "frontend/guide-test.ts",
)
TEST_DEFINITIONS = {
    ".py": r"^[ \t]*(?:async[ \t]+)?def[ \t]+test_\w+",
    ".ts": r"\b(?:it|test)(?:\.each\([^)]*\))?\s*\(",
    ".tsx": r"\b(?:it|test)(?:\.each\([^)]*\))?\s*\(",
}
LOWER_IS_WEAKER = r"(fail[_-]under|cov-fail-under|min[_-]coverage)\D{0,4}(\d+(?:\.\d+)?)"
HIGHER_IS_WEAKER = (
    r"(max-complexity|max-args|max-branches|max-returns|max-statements|max-warnings)\D{0,4}(\d+(?:\.\d+)?)"
)
MIGRATIONS = ("backend/migrations/versions/*",)
DATA_LOSS = {"drop_column", "drop_table"}
DATA_LOSS_SQL = re.compile(r"\b(truncate|delete\s+from)\b", re.IGNORECASE)
DROPPED_SQL = re.compile(r'\bdrop\s+"?(\w+)', re.IGNORECASE)
KEEPS_DATA = {
    "constraint", "default", "expression", "function", "identity", "index", "not", "policy", "rule", "trigger", "view",
}
LINT_OFF = r"\"[\w@/-]+\"\s*:\s*(?:\[\s*)?\"(?:off|allow|warn)\""
WEAKER_MYPY = {"ignore_errors": True, "ignore_missing_imports": True, "strict": False, "follow_imports": "skip"}
TEST_FOLDERS = ("backend/app/", "backend/tests/", "frontend/src/", "frontend/e2e/")
HUMAN_OWNED = ("*/acceptance/*", "acceptance/*")
CHECKER_CONFIG = (
    "Makefile",
    "verify.mk",
    "verify.project.json",
    "scripts/*",
    ".claude/*",
    ".githooks/*",
    ".github/*",
    "backend/pyproject.toml",
    "backend/ruff-base.toml",
    "backend/.importlinter",
    "frontend/package.json",
    "frontend/.oxlintrc*.json",
    "frontend/tsconfig*.json",
    "frontend/knip.json",
    "frontend/sgconfig*.yml",
    "frontend/own-look.ts",
    "frontend/motion-rules.ts",
    "frontend/contrast.ts",
    "frontend/same-picture.ts",
    "frontend/.ast-grep/*",
    "frontend/.impeccable/*",
    ".impeccable/*",
    "frontend/vite.config.*",
    "frontend/vitest.config.*",
    "frontend/playwright.*",
    "frontend/guide-test.ts",
    "frontend/accepted.ts",
    "frontend/design-scan.ts",
    "frontend/detector.ts",
    "frontend/layout-check.ts",
    "frontend/design-system.ts",
    "frontend/add-component.ts",
    "frontend/looks.ts",
    "frontend/canvas.ts",
    "frontend/browser-test.ts",
    "frontend/pnpm-workspace.yaml",
)
DESIGN_SYSTEM = (
    "frontend/src/index.css",
    "frontend/src/components/ui/*",
    "frontend/src/components/patterns/*",
    "frontend/src/components/design-guide.tsx",
)
APPROVED_SCREENS = ("design/*/*.png",)
REFACTOR_PICTURES = ("design/*/before/*", "design/*/after/*")
GUIDE_TEST = "frontend/guide-test.ts"
OLD_GUIDE_TEST = "frontend/e2e/design.spec.ts"
IN_THE_GUIDE_TEST = {
    "the design guide looks right on ${size.name} in ${theme}",
    "what opens in the design guide looks right on ${size.name} in ${theme}",
    "default controls share height, corners and text size on ${size.name}",
}
DIFF_RULES = {
    "test-file-deleted", "fewer-tests", "test-checks-nothing", "lint-rule-off", "snapshot-flag",
    "threshold-loosened", "refactor-changed", "motion-checks-off",
}
STYLES = "frontend/src/index.css"
OWN_MOTION = re.compile(r"--motion-quick\s*:")
ADVICE = (
    "What to do: remove the weakening and fix the cause in the code. "
    "If a test or a check is itself wrong, stop and tell the user. "
    "If the user has already said that they want one of these, run the `make accept` command behind it with their reason, "
    "which asks them once more and writes it down in accepted.json. "
    "On a pull request a person reads this list and adds the `ratchet-override` label. Never add that label yourself."
)


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, errors="replace", check=False
    )


def resolve_base(requested: str) -> str | None:
    if git("rev-parse", "--verify", "-q", "HEAD").returncode != 0:
        return None
    candidates = [requested] if requested else ["origin/main", "main"]
    for candidate in candidates:
        if git("rev-parse", "--verify", "-q", candidate).returncode != 0:
            continue
        merge_base = git("merge-base", candidate, "HEAD").stdout.strip()
        return merge_base or candidate
    return "HEAD"


def branch_name() -> str:
    return os.environ.get("GITHUB_HEAD_REF") or git("branch", "--show-current").stdout.strip()


def changed_files(base: str) -> dict[str, str]:
    changes: dict[str, str] = {}
    for line in git("diff", "--name-status", "--no-renames", base).stdout.splitlines():
        status, _, path = line.partition("\t")
        changes[path] = status[:1]
    for path in git("ls-files", "--others", "--exclude-standard").stdout.splitlines():
        changes[path] = "A"
    return changes


def matches(path: str, patterns: tuple[str, ...]) -> bool:
    return any(fnmatch(path, pattern) or fnmatch(Path(path).name, pattern) for pattern in patterns)


def before(base: str, path: str) -> str:
    shown = git("show", f"{base}:{path}")
    return shown.stdout if shown.returncode == 0 else ""


def after(path: str) -> str:
    target = ROOT / path
    if not target.is_file():
        return ""
    return target.read_text(errors="replace")


def count(pattern: str, text: str) -> int:
    return len(re.findall(pattern, text, flags=re.MULTILINE))


def rule_name(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")


def diff_rules() -> set[str]:
    return DIFF_RULES | {rule_name(label) for label in (*SUPPRESSIONS, *SKIPS)}


def marker_findings(base: str, changes: dict[str, str]) -> list[Weakness]:
    findings = []
    code = [p for p in changes if p.endswith(CODE_SUFFIXES) and not matches(p, NOT_COUNTED)]
    for label, pattern in {**SUPPRESSIONS, **SKIPS}.items():
        deltas = {p: count(pattern, after(p)) - count(pattern, before(base, p)) for p in code}
        if sum(deltas.values()) > 0:
            findings.extend(
                Weakness(rule_name(label), path, f"new {label}: {more} more than on the base branch, in {path}", more)
                for path, more in sorted(deltas.items())
                if more > 0
            )
    return findings


def moved_tests(base: str, changes: dict[str, str]) -> dict[str, str]:
    if not any(status == "D" and matches(path, TEST_FILES) for path, status in changes.items()):
        return {}
    return {
        old: new
        for old, new in moved_files(ROOT, base).items()
        if matches(old, TEST_FILES) and matches(new, TEST_FILES) and new.startswith(TEST_FOLDERS)
    }


def replaced_by_the_guide_test(base: str, path: str) -> bool:
    if path != OLD_GUIDE_TEST or not (ROOT / GUIDE_TEST).is_file():
        return False
    return set(checks_per_test(path, before(base, path))) <= IN_THE_GUIDE_TEST


def test_findings(base: str, changes: dict[str, str], moved: dict[str, str]) -> list[Weakness]:
    tests = [p for p in changes if matches(p, TEST_FILES)]
    deleted = [p for p in tests if changes[p] == "D" and p not in moved]
    findings = [
        Weakness("test-file-deleted", path, f"test file deleted: {path}")
        for path in deleted
        if not replaced_by_the_guide_test(base, path)
    ]
    deltas = {
        path: count(pattern, after(path)) - count(pattern, before(base, path))
        for path in tests
        if path not in deleted and (pattern := TEST_DEFINITIONS.get(Path(path).suffix)) is not None
    }
    if sum(deltas.values()) < 0:
        findings.extend(
            Weakness("fewer-tests", path, f"fewer tests than on the base branch: {path} ({delta})", -delta)
            for path, delta in deltas.items()
            if delta < 0
        )
    return findings


def emptied_findings(base: str, changes: dict[str, str], moved: dict[str, str]) -> tuple[list[Weakness], list[str]]:
    empty, fewer = [], []
    came_from = {new: old for old, new in moved.items()}
    for path in changes:
        if matches(path, TEST_FILES) and path not in moved:
            now_empty, now_fewer = compare(path, before(base, came_from.get(path, path)), after(path))
            empty.extend(
                Weakness("test-checks-nothing", test, f"test that checks nothing: {test}. Assert what the code should do") for test in now_empty
            )
            fewer.extend(now_fewer)
    return empty, fewer


def added_lines(base: str, path: str) -> str:
    old = set(before(base, path).splitlines())
    return "\n".join(line for line in after(path).splitlines() if line not in old)


def toml(text: str) -> dict[str, Any]:
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return {}


def python_lint_gaps(text: str) -> set[str]:
    data = toml(text)
    tools = data.get("tool", {})
    ruff = tools.get("ruff", data)
    lint = ruff.get("lint", {})
    gaps = {f"Ruff {rule}" for key in ("ignore", "extend-ignore") for rule in lint.get(key, [])}
    for key in ("per-file-ignores", "extend-per-file-ignores"):
        gaps |= {f"Ruff {rule} in {where}" for where, rules in lint.get(key, {}).items() for rule in rules}
    gaps |= {f"Ruff in {where}" for key in ("exclude", "extend-exclude") for where in (*ruff.get(key, []), *lint.get(key, []))}
    mypy = tools.get("mypy", {})
    for part in (mypy, *mypy.get("overrides", [])):
        where = f" in {part['module']}" if "module" in part else ""
        gaps |= {f"mypy {code}{where}" for code in part.get("disable_error_code", [])}
        gaps |= {f"mypy {key}{where}" for key, weak in WEAKER_MYPY.items() if part.get(key) == weak}
    return gaps


def selected_rules(text: str) -> set[str]:
    data = toml(text)
    return set(data.get("tool", {}).get("ruff", data).get("lint", {}).get("select", []))


def lint_findings(base: str, changes: dict[str, str]) -> list[Weakness]:
    findings = []
    for path in changes:
        old, new = before(base, path), after(path)
        if not old or not new:
            continue
        off: set[str] = set()
        if matches(path, ("backend/pyproject.toml", "backend/ruff-base.toml")):
            off = python_lint_gaps(new) - python_lint_gaps(old)
            off |= {f"Ruff {rule}" for rule in selected_rules(old) - selected_rules(new) if selected_rules(new)}
        elif matches(path, ("frontend/.oxlintrc*.json",)) and count(LINT_OFF, new) > count(LINT_OFF, old):
            off = {found.split('"')[1] for found in re.findall(LINT_OFF, added_lines(base, path))} or {"a rule"}
        findings.extend(Weakness("lint-rule-off", f"{path}: {rule}", f"lint rule turned off in {path}: {rule}") for rule in sorted(off))
    return findings


def config_findings(base: str, changes: dict[str, str]) -> list[Weakness]:
    findings = []
    for path in changes:
        if path.endswith(CODE_SUFFIXES) and not matches(path, CHECKER_CONFIG):
            continue
        if matches(path, ("scripts/*", "*.lock", "pnpm-lock.yaml", "*.md")):
            continue
        if flags := count(SNAPSHOT_FLAGS, added_lines(base, path)):
            findings.append(Weakness("snapshot-flag", path, f"snapshot-rewriting flag added in {path}", flags))
        old_text, new_text = before(base, path), after(path)
        for pattern, weaker in ((LOWER_IS_WEAKER, -1), (HIGHER_IS_WEAKER, 1)):
            old_values = {key: float(value) for key, value in re.findall(pattern, old_text)}
            for key, value in re.findall(pattern, new_text):
                previous = old_values.get(key)
                if previous is not None and (float(value) - previous) * weaker > 0:
                    loosened = f"threshold loosened in {path}: {key} {previous:g} -> {float(value):g}"
                    again = sum(found.where.startswith(f"{path}: {key}") for found in findings)
                    where = f"{path}: {key}" + (f", number {again + 1}" if again else "")
                    findings.append(Weakness("threshold-loosened", where, loosened, float(value)))
    return findings


def path_findings(changes: dict[str, str]) -> list[Weakness]:
    findings = []
    for path, status in changes.items():
        if status in "MD" and matches(path, MIGRATIONS):
            changed = f"migration already on the base branch was changed: {path}. Add a new migration instead"
            findings.append(Weakness("old-migration-changed", path, changed))
        if matches(path, HUMAN_OWNED):
            findings.append(Weakness("acceptance-test-changed", path, f"human-owned acceptance test changed: {path}"))
    return findings


def deletes_data(node: ast.AST) -> bool:
    if isinstance(node, ast.Call):
        return isinstance(node.func, ast.Attribute) and node.func.attr in DATA_LOSS
    if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
        return False
    dropped = {word.lower() for word in DROPPED_SQL.findall(node.value)}
    return bool(DATA_LOSS_SQL.search(node.value)) or bool(dropped - KEEPS_DATA)


def drops_in_upgrade(source: str) -> list[int]:
    return sorted(
        {
            node.lineno
            for upgrade in ast.parse(source).body
            if isinstance(upgrade, ast.FunctionDef) and upgrade.name == "upgrade"
            for node in ast.walk(upgrade)
            if deletes_data(node)
        }
    )


def sample_was_removed(base: str) -> bool:
    ours = HOME / SAMPLE_FOLDER / MODELS
    return ours.is_file() and before(base, str(MODELS)) == ours.read_text() and not left_in_the_app(ROOT)


def tests_to_judge(changes: dict[str, str], *, removed: bool) -> dict[str, str]:
    return {
        path: status
        for path, status in changes.items()
        if not Path(path).is_relative_to(SAMPLE_FOLDER) and not (removed and is_from_the_sample(path))
    }


def only_drops_the_sample(source: str) -> bool:
    [upgrade] = [node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef) and node.name == "upgrade"]
    steps = [ast.unparse(step) for step in upgrade.body if not (isinstance(step, ast.Expr) and isinstance(step.value, ast.Constant))]
    return steps == [f"op.drop_table({SAMPLE_PLURAL!r})"]


def data_loss_findings(changes: dict[str, str], *, removed: bool) -> list[Weakness]:
    findings = []
    for path, status in changes.items():
        if status != "A" or not path.endswith(".py") or not matches(path, MIGRATIONS):
            continue
        drops = drops_in_upgrade(after(path))
        if drops and not (removed and only_drops_the_sample(after(path))):
            deletes = (
                f"new migration deletes stored data: {path}, line {', '.join(map(str, drops))}. "
                "If this is a rename, use op.alter_column(..., new_column_name=...) or op.rename_table(...). "
                "If the data should go, stop and ask the user"
            )
            findings.append(Weakness("data-deleted", path, deletes))
    return findings


def python_packages(text: str) -> set[str]:
    if not text.strip():
        return set()
    data = tomllib.loads(text)
    requirements = list(data.get("project", {}).get("dependencies", []))
    for group in data.get("dependency-groups", {}).values():
        requirements.extend(item for item in group if isinstance(item, str))
    return {re.split(r"[^A-Za-z0-9_.-]", item.strip(), maxsplit=1)[0].lower() for item in requirements}


def node_packages(text: str) -> set[str]:
    if not text.strip():
        return set()
    data = json.loads(text)
    return {*data.get("dependencies", {}), *data.get("devDependencies", {})}


def settings_only(path: str, text: str) -> object:
    if path == "frontend/package.json":
        try:
            manifest = json.loads(text)
        except ValueError:
            return text
        return {key: value for key, value in manifest.items() if key not in ("dependencies", "devDependencies")}
    if path == "backend/pyproject.toml" and toml(text):
        data = toml(text)
        data.get("project", {}).pop("dependencies", None)
        data.pop("dependency-groups", None)
        return data
    return text


def changed_checker_files(base: str, changes: dict[str, str]) -> list[str]:
    return sorted(
        path
        for path in changes
        if matches(path, CHECKER_CONFIG) and settings_only(path, before(base, path)) != settings_only(path, after(path))
    )


def design_value(text: str) -> str:
    try:
        settings = json.loads(text) if text.strip() else {}
    except ValueError:
        return "unreadable"
    value = settings.get("design") if isinstance(settings, dict) else None
    return "not set" if value is None else json.dumps(value)


def design_findings(base: str, changes: dict[str, str]) -> list[Weakness]:
    if "app.json" not in changes:
        return []
    old, new = design_value(before(base, "app.json")), design_value(after("app.json"))
    if old in ("not set", "unreadable") or new != "not set":
        return []
    gone = (
        f'app.json no longer has "design" (it was {old} on the base branch), which turns the design gate off. '
        "Put it back. Only the user changes it, with `make design-approved`"
    )
    return [Weakness("design-gate-off", "app.json", gone)]


def has_own_motion(css: str) -> bool:
    return bool(OWN_MOTION.search(re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)))


def motion_findings(base: str, changes: dict[str, str]) -> list[Weakness]:
    if STYLES not in changes or not has_own_motion(before(base, STYLES)) or has_own_motion(after(STYLES)):
        return []
    gone = (
        f"{STYLES} no longer sets --motion-quick. Without it the checks of motion, the focus outline, "
        "the colours in use and busy buttons stop. Put it back"
    )
    return [Weakness("motion-checks-off", STYLES, gone)]


def baseline_findings(base: str, changes: dict[str, str]) -> tuple[list[Weakness], list[Weakness]]:
    if BASELINE not in changes or not after(BASELINE):
        return [], []
    try:
        version, now = parse_baseline(after(BASELINE))
        old_version, old = parse_baseline(before(base, BASELINE)) if before(base, BASELINE) else (None, None)
    except BaselineError as broken:
        return [Weakness("baseline-raised", BASELINE, str(broken))], []
    if old is None:
        first = f"a first {BASELINE} allows {problems(now.total())}. A person must agree to start from these"
        return [], [Weakness("first-baseline", BASELINE, first)]
    grown = [
        f"{key.path} {key.rule} {allowed} -> {number}"
        for key, (allowed, number) in worse(now, after_moves(old, moved_files(ROOT, base))).items()
    ]
    if not grown:
        return [], []
    listed = f"{BASELINE} allows more than on the base branch: {', '.join(grown)}"
    if version != old_version:
        came = f"{listed}. The template changed as well: a person must check that these come from its new rules"
        return [], [Weakness("baseline-after-update", BASELINE, came)]
    return [Weakness("baseline-raised", BASELINE, f"{listed}. The number can only go down: fix the code instead")], []


def accepted_entries(text: str) -> tuple[list[Entry], list[Weakness]]:
    try:
        entries = parse_accepted(text)
    except AcceptedError as broken:
        return [], [Weakness("exceptions-unreadable", ACCEPTED, f"{broken}. Repair it, or restore it from git")]
    refused = [
        Weakness("exception-refused", entry.shown(), f"{ACCEPTED} has an exception for {entry.shown()}. {why}")
        for entry in entries
        if (why := refusal(entry.rule))
    ]
    return entries, refused


def with_exceptions(base: str, findings: list[Weakness]) -> tuple[list[Weakness], list[Weakness], list[str]]:
    entries, wrong = accepted_entries(after(ACCEPTED))
    earlier, _ = accepted_entries(before(base, ACCEPTED))
    added = [entry for entry in entries if entry not in earlier]
    of_the_diff = [entry for entry in added if entry.rule in diff_rules()]
    left = [found for found in findings if not any(entry.covers(found) for entry in of_the_diff)]
    for entry in of_the_diff:
        if not any(entry.covers(found) for found in findings):
            now = next((f", which is {found.number:g} now" for found in findings if found.key == entry.key), ", and nothing there needs it")
            unused = f"{ACCEPTED} has an exception for {entry.shown()}{now}. Delete the entry, or ask the user again with `make accept`"
            wrong.append(Weakness("exception-unused", entry.shown(), unused))
    listed = "; ".join(f"{entry.shown()}: {entry.reason}" for entry in added)
    asked = [Weakness(NEW_EXCEPTION, ACCEPTED, f"new exceptions in {ACCEPTED}, a person must agree to each: {listed}")] if added else []
    spent = [entry.shown() for entry in entries if entry in earlier and entry.rule in diff_rules()]
    notes = [f"exceptions in {ACCEPTED} that were for an earlier change and allow nothing now. `make accept` clears them: {', '.join(spent)}"] if spent else []
    return [*left, *wrong], asked, notes


def notes(base: str, changes: dict[str, str], *, removed: bool) -> list[str]:
    listed = []
    edited = sorted(p for p, status in changes.items() if status == "M" and matches(p, TEST_FILES))
    if edited:
        listed.append("existing tests edited, check that they still prove the same thing: " + ", ".join(edited))
    if removed:
        listed.append(f"the sample feature was removed, with its table '{SAMPLE_PLURAL}'. Check that nobody keeps real data in that table")
    design = sorted(p for p in changes if matches(p, DESIGN_SYSTEM))
    if design:
        listed.append("design system changed, look at /design in light and dark before merging: " + ", ".join(design))
    approved = sorted(p for p in changes if matches(p, APPROVED_SCREENS) and not matches(p, REFACTOR_PICTURES))
    if approved:
        listed.append(
            "pictures of approved screens changed. Only the user approves a screen: confirm they did: " + ", ".join(approved)
        )
    if "app.json" in changes:
        old, new = design_value(before(base, "app.json")), design_value(after("app.json"))
        if old != new:
            listed.append(
                f"the design approval in app.json changed from {old} to {new}. "
                "Only the user approves the design system: confirm they did"
            )
    for path, parse in (("backend/pyproject.toml", python_packages), ("frontend/package.json", node_packages)):
        if path not in changes:
            continue
        added = sorted(parse(after(path)) - parse(before(base, path)))
        if added:
            listed.append(f"new packages in {path}, confirm each one is real and wanted: " + ", ".join(added))
    return listed


def refactor_weaknesses(base: str, changes: dict[str, str], moved: dict[str, str]) -> list[Weakness]:
    found = refactor_findings(branch_name(), changes, moved, lambda path: before(base, path), after)
    return [
        Weakness("recorded-picture-changed" if fnmatch(where, RECORDED_PICTURES) else "refactor-changed", where, message, number)
        for where, message, number in found
    ]


@dataclass(frozen=True)
class Judged:
    findings: list[Weakness]
    to_accept: list[Weakness]
    notes: list[str]


def judge(base: str, changes: dict[str, str]) -> Judged:
    removed = sample_was_removed(base)
    judged = tests_to_judge(changes, removed=removed)
    moved = moved_tests(base, judged)
    empty_tests, weaker_tests = emptied_findings(base, judged, moved)
    raised, to_accept = baseline_findings(base, changes)
    findings = [
        *marker_findings(base, changes),
        *test_findings(base, judged, moved),
        *empty_tests,
        *lint_findings(base, changes),
        *config_findings(base, changes),
        *path_findings(changes),
        *data_loss_findings(changes, removed=removed),
        *design_findings(base, changes),
        *motion_findings(base, changes),
        *raised,
        *refactor_weaknesses(base, changes, moved),
    ]
    listed = notes(base, changes, removed=removed)
    if weaker_tests:
        listed.append("tests that check less than before: " + ", ".join(weaker_tests))
    checkers = changed_checker_files(base, changes)
    if checkers:
        changed = "checker configuration changed, a person must read and accept these before merging: " + ", ".join(checkers)
        to_accept.append(Weakness("checker-changed", "", changed))
    return Judged(findings, to_accept, listed)


def shown(finding: Weakness) -> str:
    return finding.message if refusal(finding.rule) else f"{finding.message}  [{finding.command()} reason=\"...\"]"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fail when a change weakens the checks: new suppressions, skipped or deleted tests, "
        "looser thresholds, edited old migrations, migrations that delete data. Lists configuration changes and new packages."
    )
    parser.add_argument("--base", default=os.environ.get("RATCHET_BASE", ""))
    args = parser.parse_args()
    base = resolve_base(args.base)
    if base is None:
        print("ratchet: no commits yet, nothing to compare")
        return 0
    changes = changed_files(base)
    judged = judge(base, changes)
    findings, asked, spent = with_exceptions(base, judged.findings)
    to_accept = [*judged.to_accept, *asked]
    listed = [*judged.notes, *spent]
    if os.environ.get("RATCHET_STRICT") == "1":
        findings = [*findings, *to_accept]
    else:
        listed.extend(each.message for each in to_accept)
    short = git("rev-parse", "--short", base).stdout.strip() or base
    lines = [f"ratchet: {len(changes)} changed files compared with {short}"]
    lines.extend(f"FAIL  {shown(finding)}" for finding in findings)
    lines.extend(f"NOTE  {note}" for note in listed)
    overridden = bool(findings) and os.environ.get("RATCHET_OVERRIDE") == "1"
    if overridden:
        lines.append("OVERRIDE  accepted by the ratchet-override label; the findings above still stand on record")
    elif findings:
        lines.append(ADVICE)
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 1 if findings and not overridden else 0


if __name__ == "__main__":
    sys.exit(main())
