from __future__ import annotations

import argparse
import ast
import io
import re
import sys
import tokenize
from pathlib import Path

from findings import Finding, as_json

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ROOTS = ("backend/app", "backend/tests", "backend/conftest.py", "scripts")
EXEMPT_PARTS = ("migrations", ".venv", "node_modules", "__pycache__")
ALLOWED_DIRECTIVES = (
    r"#\s*type:\s*ignore\[[\w\-, ]+\]\s*$",
    r"#\s*noqa:\s*[A-Z]+[0-9]+(?:\s*,\s*[A-Z]+[0-9]+)*\s*$",
    r"#\s*pragma:\s*no cover\s*$",
    r"#\s*fmt:\s*(?:off|on|skip)\s*$",
)
ROUTE_METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "trace", "websocket", "api_route"}
MODEL_ROOTS = {"BaseModel", "BaseSettings", "RootModel"}
MESSAGE = (
    "Comment found. Delete it. If it states a constraint, encode it as a type, an assertion or a test. "
    "If it explains a workaround, stop and tell the user."
)
DOCSTRING_MESSAGE = (
    "Docstring or bare string found. Docstrings are allowed only on FastAPI route functions and Pydantic models, "
    "where they become API documentation. Delete it and let names and types carry the meaning."
)
Scope = ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef


def python_files(targets: list[str]) -> list[Path]:
    found: list[Path] = []
    for target in targets:
        path = (ROOT / target).resolve() if not Path(target).is_absolute() else Path(target)
        if path.is_file() and path.suffix == ".py":
            found.append(path)
        elif path.is_dir():
            found.extend(sorted(path.rglob("*.py")))
    return [p for p in found if not any(part in EXEMPT_PARTS for part in p.parts)]


def base_names(node: ast.ClassDef) -> set[str]:
    names = set()
    for base in node.bases:
        target = base.value if isinstance(base, ast.Subscript) else base
        if isinstance(target, ast.Name):
            names.add(target.id)
        elif isinstance(target, ast.Attribute):
            names.add(target.attr)
    return names


def model_class_names(trees: list[ast.Module]) -> set[str]:
    parents: dict[str, set[str]] = {}
    for tree in trees:
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                parents.setdefault(node.name, set()).update(base_names(node))
    models = set(MODEL_ROOTS)
    grew = True
    while grew:
        grew = False
        for name, bases in parents.items():
            if name not in models and bases & models:
                models.add(name)
                grew = True
    return models


def is_route(node: Scope) -> bool:
    if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
        return False
    for decorator in node.decorator_list:
        call = decorator.func if isinstance(decorator, ast.Call) else decorator
        if isinstance(call, ast.Attribute) and call.attr in ROUTE_METHODS:
            return True
    return False


def bare_strings(statements: list[ast.stmt]) -> list[ast.Expr]:
    return [
        statement
        for statement in statements
        if isinstance(statement, ast.Expr)
        and isinstance(statement.value, ast.Constant)
        and isinstance(statement.value.value, str)
    ]


def string_findings(tree: ast.Module, models: set[str]) -> list[int]:
    lines = []
    for node in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            statements = getattr(node, field, None)
            if not isinstance(statements, list):
                continue
            strings = bare_strings(statements)
            documented = isinstance(node, Scope) and field == "body" and (
                is_route(node) or (isinstance(node, ast.ClassDef) and node.name in models)
            )
            if documented and strings and statements[0] is strings[0]:
                strings = strings[1:]
            lines.extend(statement.lineno for statement in strings)
    return lines


def comment_findings(source: str) -> list[int]:
    lines = []
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type != tokenize.COMMENT:
            continue
        if token.start == (1, 0) and token.string.startswith("#!"):
            continue
        if any(re.match(pattern, token.string) for pattern in ALLOWED_DIRECTIVES):
            continue
        lines.append(token.start[0])
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fail on code comments and stray docstrings in hand-written Python."
    )
    parser.add_argument("paths", nargs="*", default=list(DEFAULT_ROOTS))
    parser.add_argument("--json", action="store_true", help="Print the findings as data.")
    args = parser.parse_args()
    files = python_files(args.paths)
    sources = {path: path.read_text() for path in files}
    trees = {path: ast.parse(source, filename=str(path)) for path, source in sources.items()}
    scan_for_models = python_files(list(DEFAULT_ROOTS))
    model_trees = [trees[p] if p in trees else ast.parse(p.read_text()) for p in scan_for_models]
    models = model_class_names([*trees.values(), *model_trees])
    findings = []
    for path in files:
        relative = str(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path)
        findings.extend(Finding("comment", relative, MESSAGE, line) for line in comment_findings(sources[path]))
        findings.extend(Finding("docstring", relative, DOCSTRING_MESSAGE, line) for line in string_findings(trees[path], models))
    if args.json:
        print(as_json(findings))
    else:
        for finding in findings:
            print(f"{finding.path}:{finding.line}: {finding.message}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
