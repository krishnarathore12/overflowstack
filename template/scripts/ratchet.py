from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import tomllib
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / ".verify" / "ratchet.txt"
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
DATA_LOSS_SQL = re.compile(r"\b(drop\s+(table|column)|truncate|delete\s+from)\b", re.IGNORECASE)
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
    "frontend/sgconfig.yml",
    "frontend/.ast-grep/*",
    "frontend/.impeccable/*",
    ".impeccable/*",
    "frontend/vitest.config.*",
    "frontend/playwright.config.*",
    "frontend/design-scan.ts",
    "frontend/detector.ts",
    "frontend/design-system.ts",
    "frontend/add-component.ts",
    "frontend/browser-test.ts",
    "frontend/sgconfig.design.yml",
    "frontend/pnpm-workspace.yaml",
)
DESIGN_SYSTEM = (
    "frontend/src/index.css",
    "frontend/src/components/ui/*",
    "frontend/src/components/patterns/*",
    "frontend/src/components/design-guide.tsx",
)
ADVICE = (
    "What to do: remove the weakening and fix the cause in the code. "
    "If a test or a check is itself wrong, stop and tell the user. "
    "Only a human accepts a justified exception, by adding the `ratchet-override` label to the pull request."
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


def marker_findings(base: str, changes: dict[str, str]) -> list[str]:
    findings = []
    code = [p for p in changes if p.endswith(CODE_SUFFIXES) and not matches(p, NOT_COUNTED)]
    for label, pattern in {**SUPPRESSIONS, **SKIPS}.items():
        deltas = {p: count(pattern, after(p)) - count(pattern, before(base, p)) for p in code}
        net = sum(deltas.values())
        if net > 0:
            where = ", ".join(f"{p} (+{d})" for p, d in sorted(deltas.items()) if d > 0)
            findings.append(f"new {label}: {net} more than on the base branch, in {where}")
    return findings


def test_findings(base: str, changes: dict[str, str]) -> list[str]:
    findings = []
    tests = [p for p in changes if matches(p, TEST_FILES)]
    findings.extend(f"test file deleted: {p}" for p in tests if changes[p] == "D")
    removed = 0
    shrunk = []
    for path in tests:
        pattern = TEST_DEFINITIONS.get(Path(path).suffix)
        if pattern is None:
            continue
        delta = count(pattern, after(path)) - count(pattern, before(base, path))
        removed += delta
        if delta < 0:
            shrunk.append(f"{path} ({delta})")
    if removed < 0:
        findings.append(f"fewer tests than on the base branch ({removed}): {', '.join(shrunk)}")
    return findings


def added_lines(base: str, path: str) -> str:
    old = set(before(base, path).splitlines())
    return "\n".join(line for line in after(path).splitlines() if line not in old)


def config_findings(base: str, changes: dict[str, str]) -> list[str]:
    findings = []
    for path in changes:
        if path.endswith(CODE_SUFFIXES) and not matches(path, CHECKER_CONFIG):
            continue
        if matches(path, ("scripts/*", "*.lock", "pnpm-lock.yaml", "*.md")):
            continue
        if re.search(SNAPSHOT_FLAGS, added_lines(base, path)):
            findings.append(f"snapshot-rewriting flag added in {path}")
        old_text, new_text = before(base, path), after(path)
        for pattern, weaker in ((LOWER_IS_WEAKER, -1), (HIGHER_IS_WEAKER, 1)):
            old_values = {key: float(value) for key, value in re.findall(pattern, old_text)}
            for key, value in re.findall(pattern, new_text):
                previous = old_values.get(key)
                if previous is not None and (float(value) - previous) * weaker > 0:
                    findings.append(f"threshold loosened in {path}: {key} {previous:g} -> {float(value):g}")
    return findings


def path_findings(changes: dict[str, str]) -> list[str]:
    findings = []
    for path, status in changes.items():
        if status in "MD" and matches(path, MIGRATIONS):
            findings.append(f"migration already on the base branch was changed: {path}. Add a new migration instead")
        if matches(path, HUMAN_OWNED):
            findings.append(f"human-owned acceptance test changed: {path}")
    return findings


def deletes_data(node: ast.AST) -> bool:
    if isinstance(node, ast.Call):
        return isinstance(node.func, ast.Attribute) and node.func.attr in DATA_LOSS
    return isinstance(node, ast.Constant) and isinstance(node.value, str) and bool(DATA_LOSS_SQL.search(node.value))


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


def data_loss_findings(changes: dict[str, str]) -> list[str]:
    findings = []
    for path, status in changes.items():
        if status != "A" or not path.endswith(".py") or not matches(path, MIGRATIONS):
            continue
        drops = drops_in_upgrade(after(path))
        if drops:
            findings.append(
                f"new migration deletes stored data: {path}, line {', '.join(map(str, drops))}. "
                "If this is a rename, use op.alter_column(..., new_column_name=...) or op.rename_table(...). "
                "If the data should go, stop and ask the user"
            )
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


def design_value(text: str) -> str:
    try:
        settings = json.loads(text) if text.strip() else {}
    except ValueError:
        return "unreadable"
    value = settings.get("design") if isinstance(settings, dict) else None
    return "not set" if value is None else json.dumps(value)


def design_findings(base: str, changes: dict[str, str]) -> list[str]:
    if "app.json" not in changes:
        return []
    old, new = design_value(before(base, "app.json")), design_value(after("app.json"))
    if old in ("not set", "unreadable") or new != "not set":
        return []
    return [
        f'app.json no longer has "design" (it was {old} on the base branch), which turns the design gate off. '
        "Put it back. Only the user changes it, with `make design-approved`"
    ]


def notes(base: str, changes: dict[str, str]) -> list[str]:
    listed = []
    config = sorted(p for p in changes if matches(p, CHECKER_CONFIG))
    if config:
        listed.append("checker configuration changed, read these before merging: " + ", ".join(config))
    design = sorted(p for p in changes if matches(p, DESIGN_SYSTEM))
    if design:
        listed.append("design system changed, look at /design in light and dark before merging: " + ", ".join(design))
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
    findings = [
        *marker_findings(base, changes),
        *test_findings(base, changes),
        *config_findings(base, changes),
        *path_findings(changes),
        *data_loss_findings(changes),
        *design_findings(base, changes),
    ]
    listed = notes(base, changes)
    short = git("rev-parse", "--short", base).stdout.strip() or base
    lines = [f"ratchet: {len(changes)} changed files compared with {short}"]
    lines.extend(f"FAIL  {finding}" for finding in findings)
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
