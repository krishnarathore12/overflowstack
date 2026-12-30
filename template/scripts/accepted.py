from __future__ import annotations

import json
import math
import re
import shlex
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

NAME = "accepted.json"
SHOWN_NUMBER = 1
NEW_EXCEPTION = "new-exception"
ON_THE_PULL_REQUEST = "a person accepts it on the pull request, with the `ratchet-override` label"
NEVER = {
    "secret": "A credential is never accepted. Remove it, and replace it where it was issued",
    "old-migration-changed": "A migration that others have already run is never edited. Add a new one",
    "data-deleted": "Deleting stored data is never accepted here. Ask the user, and " + ON_THE_PULL_REQUEST,
    "baseline-raised": "The count of old problems only goes down. Fix the code",
    "acceptance-test-changed": "Its owner changes an acceptance test: " + ON_THE_PULL_REQUEST,
    "recorded-picture-changed": "A picture from before a refactor is put back, not replaced",
    "design-gate-off": "Only `make design-approved` changes the design setting",
    "exceptions-unreadable": f"Repair {NAME} first",
    "exception-unused": f"Delete the entry from {NAME}",
    "exception-refused": f"Delete the entry from {NAME}",
    NEW_EXCEPTION: "This one is " + ON_THE_PULL_REQUEST.replace("a person accepts it", "accepted"),
    "checker-changed": "A change to a check is read by a person: " + ON_THE_PULL_REQUEST,
    "first-baseline": "A first baseline is read by a person: " + ON_THE_PULL_REQUEST,
    "baseline-after-update": "A baseline after an update is read by a person: " + ON_THE_PULL_REQUEST,
}
SECRET = re.compile(r"secret|credential|gitleaks|password|token|api-?key", re.IGNORECASE)


class AcceptedError(Exception):
    pass


@dataclass(frozen=True)
class Weakness:
    rule: str
    where: str
    message: str
    number: float = 1
    page: str = ""

    @property
    def key(self) -> tuple[str, str, str]:
        return self.rule, self.where, self.page

    def command(self) -> str:
        page = f" page={shlex.quote(self.page)}" if self.page else ""
        return f"make accept rule={self.rule} where={shlex.quote(self.where)}{page}"


@dataclass(frozen=True)
class Entry:
    rule: str
    where: str
    reason: str
    date: str
    number: float = 1
    page: str = ""

    @property
    def key(self) -> tuple[str, str, str]:
        return self.rule, self.where, self.page

    def covers(self, found: Weakness) -> bool:
        return self.key == found.key and self.number == found.number and refusal(self.rule) == ""

    def shown(self) -> str:
        page = f" on {self.page}" if self.page else ""
        number = "" if self.number == SHOWN_NUMBER else f" ({self.number:g})"
        return f"{self.rule} at {self.where}{page}{number}"

    def stored(self) -> dict[str, object]:
        page = {"page": self.page} if self.page else {}
        number = {} if self.number == SHOWN_NUMBER else {"number": int(self.number) if self.number == int(self.number) else self.number}
        return {"rule": self.rule, "where": self.where, **page, **number, "reason": self.reason, "date": self.date}


def refusal(rule: str) -> str:
    return NEVER["secret"] if SECRET.search(rule) else NEVER.get(rule, "")


def entry_from(stored: object) -> Entry:
    if not isinstance(stored, dict) or not set(stored) <= {"rule", "where", "page", "number", "reason", "date"}:
        message = f"each entry in {NAME} has a rule, a where, a reason and a date"
        raise AcceptedError(message)
    words = {name: stored.get(name, "") for name in ("rule", "where", "reason", "date", "page")}
    number = stored.get("number", 1)
    if not all(isinstance(word, str) for word in words.values()) or not all(words[name].strip() for name in ("rule", "where", "reason", "date")):
        message = f"each entry in {NAME} has a rule, a where, a reason and a date"
        raise AcceptedError(message)
    if isinstance(number, bool) or not isinstance(number, int | float) or not math.isfinite(number):
        message = f'the "number" of an entry in {NAME} is a number'
        raise AcceptedError(message)
    return Entry(number=number, **words)


def parse(text: str) -> list[Entry]:
    if not text.strip():
        return []
    try:
        stored = json.loads(text)
    except ValueError as broken:
        message = f"{NAME} is not valid JSON ({broken})"
        raise AcceptedError(message) from broken
    if not isinstance(stored, list):
        message = f"{NAME} holds a list of entries"
        raise AcceptedError(message)
    entries = [entry_from(each) for each in stored]
    twice = sorted({entry.shown() for entry in entries if sum(other.key == entry.key for other in entries) > 1})
    if twice:
        message = f"{NAME} has more than one entry for {', '.join(twice)}"
        raise AcceptedError(message)
    return entries


def render(entries: Iterable[Entry]) -> str:
    return json.dumps([entry.stored() for entry in entries], indent=2, ensure_ascii=False) + "\n"


def scans(results: Path, suite: str = "*") -> list[dict[str, Any]]:
    return [json.loads(path.read_text()) for path in sorted(results.glob(f"{suite}/*/found-*.json"))]


def found_on_pages(results: Path, suite: str = "*") -> list[tuple[Weakness, bool]]:
    found = []
    for scan in scans(results, suite):
        for each in scan["places"]:
            place = Weakness(each["rule"], each["where"], each["text"], each["number"], each["page"])
            found.append((place, bool(each["accepted"])))
    return found
