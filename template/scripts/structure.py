from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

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


def layout_findings() -> list[str]:
    findings = []
    for entry in entries(ROOT / "backend" / "app"):
        if entry.name not in BACKEND_APP_ALLOWED:
            findings.append(
                f"backend/app/{entry.name} is outside the layout. "
                "Put feature code in backend/app/features/<name>/ and shared code in backend/app/core/."
            )
    for entry in entries(ROOT / "frontend" / "src"):
        if entry.name not in FRONTEND_SRC_ALLOWED:
            findings.append(
                f"frontend/src/{entry.name} is outside the layout. "
                "Put feature code in frontend/src/features/<name>/, shared helpers in frontend/src/lib/ "
                "and shared components in frontend/src/components/."
            )
    return findings


def feature_findings() -> list[str]:
    findings = []
    settings = project_settings()
    backend, frontend = feature_names(BACKEND_FEATURES), feature_names(FRONTEND_FEATURES)
    for name in sorted(backend):
        folder = BACKEND_FEATURES / name
        for required in BACKEND_REQUIRED:
            if not (folder / required).is_file():
                findings.append(f"backend/app/features/{name}/{required} is missing.")
        if not list((folder / "tests").glob("test_*.py")):
            findings.append(f"backend/app/features/{name}/tests/ needs at least one test_*.py file.")
    for name in sorted(frontend):
        folder = FRONTEND_FEATURES / name
        for required in FRONTEND_REQUIRED:
            if not (folder / required).is_file():
                findings.append(f"frontend/src/features/{name}/{required} is missing.")
        if not [*folder.rglob("*.test.ts"), *folder.rglob("*.test.tsx")]:
            findings.append(f"frontend/src/features/{name}/ needs at least one *.test.tsx file.")
        browser_test = E2E / f"{name}.spec.ts"
        if not browser_test.is_file():
            findings.append(f"frontend/e2e/{name}.spec.ts is missing: every frontend feature has a browser test.")
        elif "expectCleanDesign(page)" not in browser_test.read_text():
            findings.append(
                f"frontend/e2e/{name}.spec.ts never scans the rendered design. "
                "Call `await expectCleanDesign(page)` from '../design-scan.ts' with data, when empty and on an error."
            )
    for name in sorted(backend - frontend - set(settings.get("backend_only", []))):
        findings.append(
            f"Feature '{name}' exists in the backend but not in frontend/src/features/. "
            f"Create it with `make feature name={name}`, or list it under structure.backend_only in app.json."
        )
    for name in sorted(frontend - backend - set(settings.get("frontend_only", []))):
        findings.append(
            f"Feature '{name}' exists in the frontend but not in backend/app/features/. "
            f"Create it with `make feature name={name}`, or list it under structure.frontend_only in app.json."
        )
    return findings


def instruction_findings() -> list[str]:
    findings = []
    for name, limit in INSTRUCTION_LIMITS.items():
        path = ROOT / name
        if path.exists() and len(path.read_text().splitlines()) > limit:
            findings.append(f"{name} has grown past {limit} lines. {INSTRUCTION_ADVICE}")
    for relative in FORBIDDEN_INSTRUCTION_PATHS:
        if (ROOT / relative).exists():
            findings.append(f"{relative} exists. {INSTRUCTION_ADVICE}")
    for name in INSTRUCTION_LIMITS:
        for nested in tracked_files():
            if nested.name == name and nested.parent != ROOT:
                findings.append(f"{nested.relative_to(ROOT)} exists. {INSTRUCTION_ADVICE}")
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


def conflict_findings() -> list[str]:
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
                    f"{path.relative_to(ROOT)}:{number}: merge conflict marker. "
                    "Resolve the conflict, keeping both the template change and the project change."
                )
                break
    return findings


def main() -> int:
    findings = [*layout_findings(), *feature_findings(), *instruction_findings(), *conflict_findings()]
    for finding in findings:
        print(finding)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
