from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Callable, Mapping
from fnmatch import fnmatch
from typing import Any

BRANCH = "refactor/"
OPENAPI = "backend/openapi.json"
RECORDED_TESTS = ("frontend/e2e/*.spec.ts", "backend/tests/test_*.py", "backend/*/test_api*.py")
RECORDED_PICTURES = "design/*/before/*"
MIGRATIONS = "backend/migrations/versions/*.py"
METHODS = ("get", "post", "put", "patch", "delete")
IMPORT = {
    ".ts": re.compile(r"^import\b[^'\"]*['\"][^'\"]+['\"];?[ \t]*$", re.MULTILINE),
    ".py": re.compile(r"^(?:from [\w.]+ import (?:\([^)]*\)|[^\n]+)|import [^\n]+)$", re.MULTILINE),
}
PART = {
    ".ts": re.compile(r"^(?=(?:test|it|describe)\b)", re.MULTILINE),
    ".py": re.compile(r"^(?=(?:async def|def|class|@)\b|@)", re.MULTILINE),
}
UNKNOWN = "anything"
Shape = dict[str, set[str]]


def squeezed(text: str) -> str:
    return re.sub(r",(?=[)\]}])", "", re.sub(r"\s+", "", text))


def parts(suffix: str, text: str) -> list[str]:
    code = IMPORT[suffix].sub("", text).replace("keepPicture(", "expectCleanDesign(")
    return [part for piece in PART[suffix].split(code) if (part := squeezed(piece))]


def edited_tests(suffix: str, old: str, new: str) -> int:
    return sum((Counter(parts(suffix, old)) - Counter(parts(suffix, new))).values())


def shape(document: dict[str, Any], schema: dict[str, Any], where: str, seen: tuple[str, ...] = ()) -> Shape:
    reference = schema.get("$ref")
    if reference:
        name = reference.rsplit("/", 1)[-1]
        if name in seen:
            return {where: {f"the same as above, {len(seen) - seen.index(name)} levels up"}}
        return shape(document, document["components"]["schemas"][name], where, (*seen, name))
    found: Shape = {}

    def add(more: Shape) -> None:
        for place, kinds in more.items():
            found.setdefault(place, set()).update(kinds)

    for key in ("anyOf", "oneOf", "allOf"):
        for each in schema.get(key, []):
            add(shape(document, each, where, seen))
    if "type" in schema:
        add({where: {" ".join(str(schema[key]) for key in ("type", "format") if key in schema)}})
    if "enum" in schema or "const" in schema:
        add({where: {f"one of {value!r}" for value in schema.get("enum", [schema.get("const")])}})
    if isinstance(schema.get("items"), dict):
        add(shape(document, schema["items"], f"{where}[]", seen))
    for name, each in schema.get("properties", {}).items():
        add(shape(document, each, f"{where}.{name}", seen))
        add({f"{where}.{name}": {"always there" if name in schema.get("required", []) else "may be left out"}})
    return found or {where: {UNKNOWN}}


def bodies(content: dict[str, Any]) -> dict[str, Any]:
    return {kind: body.get("schema", {}) for kind, body in content.get("content", {}).items()}


def endpoints(document: dict[str, Any]) -> dict[str, tuple[Shape, Shape]]:
    found = {}
    for path, methods in document.get("paths", {}).items():
        for method in METHODS:
            if method not in methods:
                continue
            operation = methods[method]
            asked: Shape = {}
            for parameter in [*methods.get("parameters", []), *operation.get("parameters", [])]:
                where = f"{parameter['in']} {parameter['name']}"
                asked |= shape(document, parameter.get("schema", {}), where)
                asked[where] = asked.get(where, set()) | {"always there" if parameter.get("required") else "may be left out"}
            for kind, schema in bodies(operation.get("requestBody", {})).items():
                asked |= shape(document, schema, f"body {kind}")
            answered: Shape = {}
            for status, response in operation.get("responses", {}).items():
                answered[f"status {status}"] = {"answered"}
                for kind, schema in bodies(response).items():
                    answered |= shape(document, schema, f"{status} {kind}")
            address = re.sub(r"\{\w+\}", "{}", path)
            found[f"{method.upper()} {address}"] = (asked, answered)
    return found


def differences(old: Shape, new: Shape) -> list[str]:
    known = {where: kinds for where, kinds in old.items() if UNKNOWN not in kinds}
    gone = [f"{where} is gone" for where in known if where not in new]
    changed = [f"{where} was {', '.join(sorted(kinds))}" for where, kinds in known.items() if where in new and new[where] != kinds]
    return [*gone, *changed]


def api_changes(old_text: str, new_text: str) -> list[str]:
    old, new = endpoints(json.loads(old_text or "{}")), endpoints(json.loads(new_text or "{}"))
    found = []
    for address, (asked, answered) in old.items():
        if address not in new:
            found.append(f"{address} is gone")
            continue
        now_asked, now_answered = new[address]
        needed = [f"{where} is now needed" for where, kinds in now_asked.items() if where not in asked and "always there" in kinds and UNKNOWN not in asked.get(where.split(".")[0], set())]
        found.extend(f"{address}: {change}" for change in [*differences(asked, now_asked), *needed, *differences(answered, now_answered)])
    return found


def refactor_findings(
    branch: str,
    changes: Mapping[str, str],
    moved: Mapping[str, str],
    before: Callable[[str], str],
    after: Callable[[str], str],
) -> list[tuple[str, str, int]]:
    if not branch.startswith(BRANCH):
        return []
    came_from = {new: old for old, new in moved.items()}
    findings: list[tuple[str, str, int]] = []
    for path, status in changes.items():
        original = came_from.get(path, path)
        old = before(original)
        if status != "D" and old and any(fnmatch(original, pattern) for pattern in RECORDED_TESTS):
            suffix = original[original.rindex("."):]
            if edited := edited_tests(suffix, old, after(path)):
                findings.append((path, f"{path} was edited, but it records what the feature did before. Put it back and fix the code. New tests are fine", edited))
        if fnmatch(path, RECORDED_PICTURES):
            findings.append((path, f"{path} records how the page looked before. Put it back", 1))
        if status == "A" and fnmatch(path, MIGRATIONS):
            findings.append((path, f"{path} changes the database, which is not a refactor. Do that in a pull request of its own", 1))
    if OPENAPI in changes:
        try:
            findings.extend((f"{OPENAPI}: {change}", f"the API answers differently: {change}", 1) for change in api_changes(before(OPENAPI), after(OPENAPI)))
        except (ValueError, KeyError, TypeError) as broken:
            findings.append((OPENAPI, f"{OPENAPI} could not be compared ({broken}). Run `make api-types`", 1))
    return [(where, f"on a {BRANCH} branch, {message}", number) for where, message, number in findings]
