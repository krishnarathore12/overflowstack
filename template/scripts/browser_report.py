from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

FROZE_EXIT = 75
FROZE = "The browser froze in "
LINE_LENGTH = 220
COLOURS = re.compile(r"\x1b\[[0-9;]*m")
PICTURE = re.compile(r"(?:\w*Error: )?page\.screenshot: (?:Timeout|Test timeout of) \d+ms exceeded\.")
CLOSING = re.compile(r'(?:Error: )?Tearing down "context" exceeded the test timeout of \d+ms\.')
OUT_OF_TIME = re.compile(r"(?:Error: )?Test timeout of \d+ms exceeded\.")
Json = dict[str, object]


@dataclass(frozen=True)
class Test:
    key: str
    place: str
    title: str
    status: str
    left_out: bool
    errors: tuple[str, ...]

    @property
    def froze(self) -> bool:
        if self.status != "unexpected" or not self.errors:
            return False
        picture = any(PICTURE.fullmatch(error) for error in self.errors)
        signs = (PICTURE, CLOSING, OUT_OF_TIME) if picture else (CLOSING,)
        return all(any(sign.fullmatch(error) for sign in signs) for error in self.errors)

    @property
    def line(self) -> str:
        telling = [error for error in self.errors if not OUT_OF_TIME.fullmatch(error)]
        error = next(iter([*telling, *self.errors]), "no error was reported")
        return f"{self.place} {self.title}: {error}"[:LINE_LENGTH]


@dataclass(frozen=True)
class Report:
    tests: tuple[Test, ...]
    broken: bool

    @property
    def failed(self) -> list[Test]:
        return [test for test in self.tests if test.status == "unexpected"]

    @property
    def unfinished(self) -> list[Test]:
        return [test for test in self.tests if test.status == "unexpected" or test.left_out]

    @property
    def only_froze(self) -> bool:
        return bool(self.failed) and not self.broken and all(test.froze for test in self.failed)

    def passed_all(self, wanted: list[Test]) -> bool:
        passed = {test.key for test in self.tests if test.status == "expected"}
        return bool(wanted) and all(test.key in passed for test in wanted)


def first_line(message: str) -> str:
    return next((line.strip() for line in COLOURS.sub("", message).splitlines() if line.strip()), "")


def entries(owner: Json, name: str) -> list[Json]:
    found = owner.get(name)
    return [entry for entry in found if isinstance(entry, dict)] if isinstance(found, list) else []


def specs_in(suite: Json) -> Iterator[Json]:
    yield from entries(suite, "specs")
    for inner in entries(suite, "suites"):
        yield from specs_in(inner)


def tests_in(spec: Json) -> Iterator[Test]:
    for test in entries(spec, "tests"):
        status = str(test.get("status"))
        errors = [str(error.get("message", "")) for result in entries(test, "results") for error in entries(result, "errors")]
        yield Test(
            key=f"{spec.get('id')} {test.get('projectId')}",
            place=f"{spec.get('file')}:{spec.get('line')}",
            title=str(spec.get("title")),
            status=status,
            left_out=status == "skipped" and test.get("expectedStatus") != "skipped",
            errors=tuple(first_line(error) for error in errors),
        )


def read_report(path: Path) -> Report | None:
    try:
        stored = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(stored, dict):
        return None
    tests = tuple(test for suite in entries(stored, "suites") for spec in specs_in(suite) for test in tests_in(spec))
    return Report(tests, broken=bool(stored.get("errors")))


def counted(tests: list[Test]) -> str:
    return f"{len(tests)} test{'' if len(tests) == 1 else 's'}"


def it_or_they(tests: list[Test]) -> str:
    return "it" if len(tests) == 1 else "they"
