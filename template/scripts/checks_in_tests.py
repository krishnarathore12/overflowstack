from __future__ import annotations

import ast
import re
from collections import Counter
from collections.abc import Iterator

CHECKING_NAME = re.compile(r"(^|_)(assert|expect|check|verify|validate)", re.IGNORECASE)
CHECKING_METHODS = {"raises", "warns", "fail"}
MEANINGLESS = (
    ast.Constant, ast.Compare, ast.BoolOp, ast.UnaryOp, ast.Tuple, ast.List, ast.Dict,
    ast.operator, ast.unaryop, ast.boolop, ast.cmpop, ast.expr_context,
)
Function = ast.FunctionDef | ast.AsyncFunctionDef

TS_TEST = re.compile(r"^([ \t]*)(?:it|test)(?:\.(?:each|for|concurrent|sequential|only))?\s*\(", re.MULTILINE)
TS_CHECK = re.compile(r"\b(?:expect(?:\.(?:soft|poll)|[A-Z]\w*)?|(?:assert|check|verify|validate)(?:[A-Z]\w*)?)\s*\(")
TS_MEANINGLESS = re.compile(
    r"\bexpect(?:\.soft)?\s*\(\s*(?:true|false|null|undefined|\d+|'[^'\n]*'|\"[^\"\n]*\")\s*\)"
)
TS_HELPER = re.compile(r"^(?:async )?function (\w+)|^const (\w+) = (?:async )?\(", re.MULTILINE)
TS_NAME = re.compile(r"'([^'\n]+)'|\"([^\"\n]+)\"|`([^`]+)`")


def says_something(test: ast.expr) -> bool:
    if all(isinstance(node, MEANINGLESS) for node in ast.walk(test)):
        return False
    same = isinstance(test, ast.Compare) and all(ast.dump(test.left) == ast.dump(other) for other in test.comparators)
    return not same


def called(node: ast.Call) -> str:
    return node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")


def python_checks(function: Function, helpers: set[str]) -> int:
    found = 0
    for node in ast.walk(function):
        if isinstance(node, ast.Assert):
            found += says_something(node.test)
        elif isinstance(node, ast.Call):
            name = called(node)
            found += name in CHECKING_METHODS or name in helpers or bool(CHECKING_NAME.search(name))
    return found


def python_tests(source: str) -> Counter[str]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return Counter()
    functions = [node for node in ast.walk(tree) if isinstance(node, Function)]
    helpers = {f.name for f in functions if not f.name.startswith("test_") and python_checks(f, set())}
    counts: Counter[str] = Counter()
    for function in functions:
        if function.name.startswith("test_"):
            counts[function.name] += python_checks(function, helpers)
    return counts


def typescript_bodies(source: str) -> Iterator[tuple[int, int]]:
    starts = list(TS_TEST.finditer(source))
    for position, start in enumerate(starts):
        limit = starts[position + 1].start() if position + 1 < len(starts) else len(source)
        first_line = source.find("\n", start.end())
        if first_line == -1 or source[start.end() : first_line].endswith(")"):
            yield start.end(), min(limit, len(source) if first_line == -1 else first_line)
            continue
        close = re.compile(rf"^{start.group(1)}(?:\}}(?:, \w+)?)?\)$", re.MULTILINE).search(source, start.end(), limit)
        yield start.end(), close.end() if close else limit


def typescript_tests(source: str) -> Counter[str]:
    bodies = list(typescript_bodies(source))
    helpers = set()
    for found in TS_HELPER.finditer(source):
        end = re.compile(r"^\}", re.MULTILINE).search(source, found.end())
        if TS_CHECK.search(source[found.end() : end.start() if end else len(source)]):
            helpers.add(found.group(1) or found.group(2))
    counts: Counter[str] = Counter()
    for start, end in bodies:
        body = source[start:end]
        name = TS_NAME.search(body)
        checks = len(TS_CHECK.findall(body)) - len(TS_MEANINGLESS.findall(body))
        checks += sum(len(re.findall(rf"\b{helper}\(", body)) for helper in helpers if not TS_CHECK.match(f"{helper}("))
        counts[next(filter(None, name.groups())) if name else body[:40]] += checks
    return counts


def checks_per_test(path: str, source: str) -> Counter[str]:
    return python_tests(source) if path.endswith(".py") else typescript_tests(source)


def compare(path: str, old_source: str, new_source: str) -> tuple[list[str], list[str]]:
    old, new = checks_per_test(path, old_source), checks_per_test(path, new_source)
    empty = [f"{path}: {name}" for name, checks in new.items() if checks == 0 and old.get(name, 1) > 0]
    fewer = [f"{path}: {name} ({old[name]} -> {checks})" for name, checks in new.items() if 0 < checks < old.get(name, 0)]
    return empty, fewer
