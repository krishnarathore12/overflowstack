from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from findings import Finding

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
UV = ["uv", "run", "--quiet", "--locked"]
FOUND_PROBLEMS = 1
TSC_ERROR = re.compile(r"^(?P<file>[^\s(][^(]*)\((?P<line>\d+),\d+\): error (?P<rule>TS\d+): (?P<message>.*)$")
DESIGN_SYSTEM_FILES = ("frontend/src/components/ui/", "frontend/src/components/patterns/", "frontend/src/components/design-guide.tsx")
NEVER_ALLOWED = {"syntax", "invalid-syntax", "merge-conflict", "design-setting", "design-not-approved"}
Reader = Callable[[str], list[Finding]]


class ToolError(Exception):
    pass


def run(command: list[str], cwd: Path, *, worst_exit: int = FOUND_PROBLEMS) -> str:
    try:
        done = subprocess.run(command, cwd=cwd, capture_output=True, text=True, check=False)
    except FileNotFoundError as missing:
        message = f"command not found: {missing.filename}"
        raise ToolError(message) from missing
    if not 0 <= done.returncode <= worst_exit:
        message = f"{command[0]} stopped with exit code {done.returncode}, so its problems could not be counted:\n{done.stdout}{done.stderr}"
        raise ToolError(message)
    return done.stdout


def package_script(name: str, extra: str) -> list[str]:
    scripts = json.loads((FRONTEND / "package.json").read_text()).get("scripts", {})
    if name not in scripts:
        message = f'frontend/package.json has no "{name}" script.'
        raise ToolError(message)
    return ["sh", "-c", f'PATH="$PWD/node_modules/.bin:$PATH"; {scripts[name]} {extra}']


def parsed(text: str) -> Any:
    try:
        return json.loads(text)
    except ValueError as broken:
        message = f"The result could not be read as data ({broken}):\n{text[:2000]}"
        raise ToolError(message) from broken


def named(folder: Path, name: str) -> str:
    path = Path(name)
    full = (path if path.is_absolute() else folder / path).resolve()
    return str(full.relative_to(ROOT)) if full.is_relative_to(ROOT) else str(full)


def finding(rule: str | None, folder: Path, name: str | None, line: int, message: str) -> Finding:
    if not rule or not name or rule in NEVER_ALLOWED:
        problem = f"{name or 'a file'}:{line}: {message}\nA baseline cannot hold this one. Fix it first."
        raise ToolError(problem)
    return Finding(rule, named(folder, name), message, line)


def quoted(file: str) -> str:
    return "'" + file.replace("'", "'\\''") + "'" if file else ""


def ruff(file: str) -> list[Finding]:
    entries = parsed(run([*UV, "ruff", "check", "--output-format=json", file or "."], BACKEND))
    return [finding(e["code"], BACKEND, e["filename"], e["location"]["row"], e["message"]) for e in entries]


def mypy(_: str) -> list[Finding]:
    entries = [parsed(line) for line in run([*UV, "mypy", "--output=json"], BACKEND).splitlines() if line.startswith("{")]
    return [finding(e["code"], BACKEND, e["file"], e["line"], e["message"]) for e in entries if e["severity"] == "error"]


def deptry(_: str) -> list[Finding]:
    with tempfile.TemporaryDirectory() as scratch:
        report = Path(scratch) / "report.json"
        run([*UV, "deptry", ".", "--json-output", str(report)], BACKEND)
        entries = parsed(report.read_text() if report.is_file() else "")
    return [finding(e["error"]["code"], BACKEND, e["location"]["file"], e["location"]["line"] or 0, e["error"]["message"]) for e in entries]


def own_script(name: str, file: str) -> list[Finding]:
    entries = parsed(run([sys.executable, f"scripts/{name}.py", "--json", *([file] if file else [])], ROOT))
    return [finding(e["rule"], ROOT, e["path"], e["line"], e["message"]) for e in entries]


def ast_grep(name: str, file: str) -> list[Finding]:
    entries = parsed(run(package_script(name, f"--json=compact {quoted(file)}"), FRONTEND))
    return [finding(e["ruleId"], FRONTEND, e["file"], e["range"]["start"]["line"] + 1, e["message"]) for e in entries]


def oxlint(file: str) -> list[Finding]:
    entries = parsed(run(package_script("lint", f"--format=json {quoted(file)}"), FRONTEND))["diagnostics"]
    lines = [next((label["span"].get("line", 0) for label in e.get("labels", [])), 0) for e in entries]
    return [
        finding(e.get("code"), FRONTEND, e.get("filename"), line, f"{e['message']} {e.get('help', '')}".strip())
        for e, line in zip(entries, lines, strict=True)
    ]


def tsc(_: str) -> list[Finding]:
    lines = run(package_script("typecheck", "--pretty false"), FRONTEND, worst_exit=2).splitlines()
    found = []
    for line in lines:
        match = TSC_ERROR.match(line)
        if match:
            found.append(finding(match["rule"], FRONTEND, match["file"], int(match["line"]), match["message"]))
        elif not line.startswith(" "):
            message = f"This line of the type check could not be read, so its problems could not be counted:\n{line}"
            raise ToolError(message)
    return found


def from_frontend(name: str, extra: str) -> list[Finding]:
    entries = parsed(run(package_script(name, f"--json {extra}"), FRONTEND))
    return [finding(e["rule"], FRONTEND, e["path"], e["line"], e["message"]) for e in entries]


def design(file: str) -> list[Finding]:
    path = named(ROOT, file) if file else ""
    parts_only = path.startswith("frontend/src/components/ui/") or path.endswith(".css")
    found = []
    if not file or parts_only or path.startswith(DESIGN_SYSTEM_FILES):
        found += from_frontend("design-system", quoted(file))
    if not parts_only:
        found += ast_grep("design-rules", file)
        found += from_frontend("own-look", quoted(file))
        found += from_frontend("design-scan", quoted(file) or "src index.html")
    return found


def knip(_: str) -> list[Finding]:
    issues = parsed(run(package_script("knip", "--reporter json"), FRONTEND))["issues"]
    return [
        finding(f"unused-{kind}", FRONTEND, issue["file"], item.get("line", 0) if isinstance(item, dict) else 0, text_of(kind, item))
        for issue in issues
        for kind, items in issue.items()
        if isinstance(items, list)
        for item in items
    ]


def text_of(kind: str, item: object) -> str:
    parts = item if isinstance(item, list) else [item]
    return f"{kind}: " + ", ".join(str(part.get("name", part)) if isinstance(part, dict) else str(part) for part in parts)


READERS: dict[str, Reader] = {
    "structure": lambda _: own_script("structure", ""),
    "no-comments-python": lambda file: own_script("no_comments", file),
    "no-comments-typescript": lambda file: ast_grep("no-comments", file),
    "backend-lint": ruff,
    "backend-types": mypy,
    "frontend-lint": oxlint,
    "frontend-design": design,
    "frontend-types": tsc,
    "backend-unused-packages": deptry,
    "frontend-unused": knip,
}
