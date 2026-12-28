from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from design import BUILD_IT_FIRST, NOT_APPROVED, SAMPLE_FEATURE, DesignSettingError, design_state
from findings import Finding, as_json

ROOT = Path(__file__).resolve().parent.parent
BACKEND_FEATURES = ROOT / "backend" / "app" / "features"
FRONTEND_FEATURES = ROOT / "frontend" / "src" / "features"
E2E = ROOT / "frontend" / "e2e"
BACKEND_REQUIRED = ("__init__.py", "router.py", "schemas.py", "service.py")
FRONTEND_REQUIRED = ("index.ts",)
BACKEND_APP_ALLOWED = {"__init__.py", "main.py", "openapi.py", "registry.py", "core", "features", "py.typed"}
FRONTEND_SRC_ALLOWED = {
    "main.tsx",
    "app.tsx",
    "router.ts",
    "routeTree.gen.ts",
    "routes",
    "index.css",
    "vite-env.d.ts",
    "features",
    "components",
    "lib",
    "test",
}
IGNORED_NAMES = {"__pycache__", ".DS_Store"}
INSTRUCTION_LIMITS = {"AGENTS.md": 6, "CLAUDE.md": 2}
FORBIDDEN_INSTRUCTION_PATHS = (".claude/rules", ".cursor/rules", ".cursorrules", ".github/copilot-instructions.md")
SKILLS = ROOT / ".claude" / "skills"
SKILL_LINE_LIMIT = 80
CONFLICT_PREFIXES = ("<<<<<<< ", ">>>>>>> ")
TEXT_SUFFIXES = {
    ".py", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".json", ".toml", ".yml", ".yaml",
    ".md", ".mk", ".sh", ".css", ".html", ".ini", ".cfg", ".txt", "",
}
INSTRUCTION_ADVICE = (
    "Rules for agents live in checks, not prose. Turn the rule into a lint rule, a type, a test, "
    "or the failure message of a script under scripts/, then delete the text."
)


def entries(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir() if p.name not in IGNORED_NAMES)


def feature_names(folder: Path) -> set[str]:
    return {p.name for p in entries(folder) if p.is_dir() and holds_files(p)}


def holds_files(folder: Path) -> bool:
    return any(p.is_file() and not IGNORED_NAMES & set(p.parts) for p in folder.rglob("*"))


def project_settings() -> dict[str, list[str]]:
    path = ROOT / "app.json"
    if not path.exists():
        return {}
    settings = json.loads(path.read_text()).get("structure", {})
    return {key: list(value) for key, value in settings.items()}


def layout_findings() -> list[Finding]:
    findings = []
    for entry in entries(ROOT / "backend" / "app"):
        if entry.name not in BACKEND_APP_ALLOWED:
            findings.append(
                Finding(
                    "outside-the-layout",
                    f"backend/app/{entry.name}",
                    f"backend/app/{entry.name} is outside the layout. "
                    "Put feature code in backend/app/features/<name>/ and shared code in backend/app/core/.",
                )
            )
    for entry in entries(ROOT / "frontend" / "src"):
        if entry.name not in FRONTEND_SRC_ALLOWED:
            findings.append(
                Finding(
                    "outside-the-layout",
                    f"frontend/src/{entry.name}",
                    f"frontend/src/{entry.name} is outside the layout. "
                    "Put feature code in frontend/src/features/<name>/, shared helpers in frontend/src/lib/ "
                    "and shared components in frontend/src/components/.",
                )
            )
    return findings


def feature_findings() -> list[Finding]:
    findings = []
    settings = project_settings()
    backend, frontend = feature_names(BACKEND_FEATURES), feature_names(FRONTEND_FEATURES)
    for name in sorted(backend):
        folder = BACKEND_FEATURES / name
        for required in BACKEND_REQUIRED:
            if not (folder / required).is_file():
                findings.append(
                    Finding(
                        "feature-file-missing",
                        f"backend/app/features/{name}/{required}",
                        f"backend/app/features/{name}/{required} is missing.",
                    )
                )
        if not list((folder / "tests").glob("test_*.py")):
            findings.append(
                Finding(
                    "feature-without-tests",
                    f"backend/app/features/{name}/tests",
                    f"backend/app/features/{name}/tests/ needs at least one test_*.py file.",
                )
            )
    for name in sorted(frontend):
        folder = FRONTEND_FEATURES / name
        for required in FRONTEND_REQUIRED:
            if not (folder / required).is_file():
                findings.append(
                    Finding(
                        "feature-file-missing",
                        f"frontend/src/features/{name}/{required}",
                        f"frontend/src/features/{name}/{required} is missing.",
                    )
                )
        if not [*folder.rglob("*.test.ts"), *folder.rglob("*.test.tsx")]:
            findings.append(
                Finding(
                    "feature-without-tests",
                    f"frontend/src/features/{name}",
                    f"frontend/src/features/{name}/ needs at least one *.test.tsx file.",
                )
            )
        browser_test = E2E / f"{name}.spec.ts"
        if not browser_test.is_file():
            findings.append(
                Finding(
                    "feature-without-browser-test",
                    f"frontend/e2e/{name}.spec.ts",
                    f"frontend/e2e/{name}.spec.ts is missing: every frontend feature has a browser test.",
                )
            )
        elif "expectCleanDesign(page)" not in browser_test.read_text():
            findings.append(
                Finding(
                    "browser-test-without-design-scan",
                    f"frontend/e2e/{name}.spec.ts",
                    f"frontend/e2e/{name}.spec.ts never scans the rendered design. "
                    "Call `await expectCleanDesign(page)` from '../design-scan.ts' with data, when empty and on an error.",
                )
            )
    for name in sorted(backend - frontend - set(settings.get("backend_only", []))):
        findings.append(
            Finding(
                "feature-on-one-side",
                f"backend/app/features/{name}",
                f"Feature '{name}' exists in the backend but not in frontend/src/features/. "
                f"Create it with `make feature name={name}`, or list it under structure.backend_only in app.json.",
            )
        )
    for name in sorted(frontend - backend - set(settings.get("frontend_only", []))):
        findings.append(
            Finding(
                "feature-on-one-side",
                f"frontend/src/features/{name}",
                f"Feature '{name}' exists in the frontend but not in backend/app/features/. "
                f"Create it with `make feature name={name}`, or list it under structure.frontend_only in app.json.",
            )
        )
    return findings


def design_findings() -> list[Finding]:
    try:
        design = design_state()
    except DesignSettingError as problem:
        return [Finding("design-setting", "app.json", str(problem))]
    if design != NOT_APPROVED:
        return []
    added = (feature_names(BACKEND_FEATURES) | feature_names(FRONTEND_FEATURES)) - {SAMPLE_FEATURE}
    return [
        Finding(
            "design-not-approved",
            "app.json",
            f'Feature \'{name}\' was added before the design system was approved (app.json has "design": "none"). '
            f"{BUILD_IT_FIRST}",
        )
        for name in sorted(added)
    ]


def instruction_findings() -> list[Finding]:
    findings = []
    for name, limit in INSTRUCTION_LIMITS.items():
        path = ROOT / name
        if path.exists() and len(path.read_text().splitlines()) > limit:
            findings.append(Finding("long-instructions", name, f"{name} has grown past {limit} lines. {INSTRUCTION_ADVICE}"))
    for relative in FORBIDDEN_INSTRUCTION_PATHS:
        if (ROOT / relative).exists():
            findings.append(Finding("instructions-elsewhere", relative, f"{relative} exists. {INSTRUCTION_ADVICE}"))
    for name in INSTRUCTION_LIMITS:
        for nested in tracked_files():
            if nested.name == name and nested.parent != ROOT:
                findings.append(
                    Finding(
                        "instructions-elsewhere",
                        str(nested.relative_to(ROOT)),
                        f"{nested.relative_to(ROOT)} exists. {INSTRUCTION_ADVICE}",
                    )
                )
    return findings


def make_targets() -> set[str]:
    makefiles = [path for path in (ROOT / "Makefile", ROOT / "verify.mk") if path.is_file()]
    return {name for path in makefiles for name in re.findall(r"^([a-z][\w-]*):", path.read_text(), flags=re.MULTILINE)}


def skill_findings() -> list[Finding]:
    findings = []
    targets = make_targets()
    for path in tracked_files():
        if path.name != "SKILL.md" or not path.is_relative_to(SKILLS):
            continue
        shown = path.relative_to(ROOT)
        text = path.read_text()
        front = re.match(r"---\n(.*?)\n---\n", text, flags=re.DOTALL)
        fields = dict(re.findall(r"^(\w[\w-]*):[ \t]*(.*)$", front.group(1), flags=re.MULTILINE)) if front else {}
        if fields.get("name") != path.parent.name:
            findings.append(
                Finding(
                    "skill-header",
                    str(shown),
                    f"{shown}: `name` in the header must be '{path.parent.name}', the folder it is in.",
                )
            )
        if not fields.get("description"):
            findings.append(
                Finding("skill-header", str(shown), f"{shown}: the header needs a `description` that says when to use the skill.")
            )
        if len(text.splitlines()) > SKILL_LINE_LIMIT:
            findings.append(
                Finding(
                    "long-skill",
                    str(shown),
                    f"{shown} has grown past {SKILL_LINE_LIMIT} lines. Skills hold steps, not rules: move its rules into checks. "
                    "Install a skill somebody else wrote in ~/.claude/skills instead.",
                )
            )
        findings.extend(
            Finding(
                "unknown-command",
                str(shown),
                f"{shown} mentions `make {target}`, which does not exist. Run `make help` for the commands.",
            )
            for target in sorted(set(re.findall(r"`make ([a-z][\w-]*)", text)) - targets)
        )
    return findings


def tracked_files() -> list[Path]:
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if listed.returncode == 0:
        return [ROOT / line for line in listed.stdout.splitlines() if (ROOT / line).is_file()]
    skipped = {"node_modules", ".venv", ".git", "dist", ".verify"}
    return [p for p in ROOT.rglob("*") if p.is_file() and not skipped & set(p.parts)]


def conflict_findings() -> list[Finding]:
    findings = []
    for path in tracked_files():
        if path.suffix not in TEXT_SUFFIXES or path.stat().st_size > 2_000_000:
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            if line.startswith(CONFLICT_PREFIXES):
                findings.append(
                    Finding(
                        "merge-conflict",
                        str(path.relative_to(ROOT)),
                        f"{path.relative_to(ROOT)}:{number}: merge conflict marker. "
                        "Resolve the conflict, keeping both the template change and the project change.",
                    )
                )
                break
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="Fail when files are not where the layout wants them.")
    parser.add_argument("--json", action="store_true", help="Print the findings as data.")
    args = parser.parse_args()
    findings = [
        *layout_findings(),
        *feature_findings(),
        *design_findings(),
        *instruction_findings(),
        *skill_findings(),
        *conflict_findings(),
    ]
    if args.json:
        print(as_json(findings))
        return 1 if findings else 0
    for finding in findings:
        print(finding.message)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
