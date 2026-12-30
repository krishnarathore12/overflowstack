from __future__ import annotations

import argparse
import datetime
import os
import re
import sys
from pathlib import Path

from accepted import NAME, AcceptedError, Entry, Weakness, found_on_pages, parse, refusal, render, scans
from ratchet import before, changed_files, diff_rules, judge, resolve_base

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / NAME
RESULTS = ROOT / "frontend" / "test-results"
SHORTEST_REASON = 10
MOST_SHOWN = 20
HAS_A_NAME = re.compile(r"(?:^|\s)#[^\s>:.\[]+$|^(?:inside )?the page$")
BROWSER_CHECKS = "`make check name=browser-tests,design-guide`"


class Refusal(Exception):
    pass


def entries() -> list[Entry]:
    return parse(FILE.read_text() if FILE.is_file() else "")


def in_the_diff() -> list[Weakness]:
    base = resolve_base("")
    return judge(base, changed_files(base)).findings if base else []


def on_the_pages() -> list[Weakness]:
    return list({place.key: place for place, _ in found_on_pages(RESULTS)}.values())


def what_there_is(found: list[Weakness]) -> str:
    allowed = [place for place in found if not refusal(place.rule)]
    if not allowed:
        return f"Nothing fails there now that could be accepted. A problem on a page is known only after {BROWSER_CHECKS}."
    lines = [f'  {place.command()} reason="..."' for place in allowed[:MOST_SHOWN]]
    more = [f"  and {len(allowed) - MOST_SHOWN} more"] if len(allowed) > MOST_SHOWN else []
    return "\n".join(["These can be accepted, each by itself:", *lines, *more])


def the_one(rule: str, where: str, page: str) -> Weakness:
    if why := refusal(rule):
        message = f"{rule} cannot be accepted here. {why}."
        raise Refusal(message)
    found = in_the_diff() if rule in diff_rules() else on_the_pages()
    same = [place for place in found if place.rule == rule and place.where == where and page in ("", place.page)]
    if len(same) > 1:
        pages = ", ".join(f"page={place.page}" for place in same)
        message = f"{rule} at {where} is on more than one page, and an exception is for one. Add one of: {pages}"
        raise Refusal(message)
    if not same:
        message = f"There is no {rule} at '{where}'{f' on {page}' if page else ''}. {what_there_is([*in_the_diff(), *on_the_pages()])}"
        raise Refusal(message)
    if rule not in diff_rules() and not HAS_A_NAME.search(where):
        message = (
            f"'{where}' has no name of its own, so a change to the page could move the exception to something else. "
            f"Give that element an id, run {BROWSER_CHECKS} again, and accept the place it names then."
        )
        raise Refusal(message)
    return same[0]


def still_counts(entry: Entry) -> bool:
    base = resolve_base("")
    earlier = parse(before(base, NAME)) if base else []
    return not (entry.rule in diff_rules() and entry in earlier)


def accept(rule: str, where: str, page: str, reason: str) -> int:
    if len(reason) < SHORTEST_REASON:
        message = 'Say why the user wants it, in their words: reason="Outlined answer rows, approved in the drawing"'
        raise Refusal(message)
    known = entries()
    place = the_one(rule, where, page)
    today = datetime.datetime.now(tz=datetime.UTC).astimezone().date().isoformat()
    entry = Entry(place.rule, place.where, reason, today, place.number, place.page)
    kept = [each for each in known if each.key != entry.key and still_counts(each)]
    FILE.write_text(render([*kept, entry]))
    print(f"Wrote to {NAME}: {entry.shown()}. {reason}")
    print("It counts here from now on. On the pull request a person adds the `ratchet-override` label once, and after the merge it needs no label.")
    return 0


def unused() -> int:
    used = {place.key: place for place, accepted in found_on_pages(RESULTS) if accepted}
    left = [entry for entry in entries() if entry.rule not in diff_rules() and not (entry.key in used and entry.covers(used[entry.key]))]
    pages = {scan["page"] for scan in scans(RESULTS)}
    for entry in left:
        if entry.page in pages:
            print(f"{NAME} has an exception for {entry.shown()}, and the page does not need it any more. Delete the entry.")
        else:
            print(f"{NAME} has an exception for {entry.shown()}, but no test scanned that page. Run {BROWSER_CHECKS} first. If the page is gone, delete the entry.")
    return 1 if left else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Write down one exception that the user agreed to, in one place.")
    parser.add_argument("--unused", action="store_true", help="Fail when an exception for a page matches nothing. Run the browser tests first.")
    args = parser.parse_args()
    asked = {name: os.environ.get(f"ACCEPT_{name.upper()}", "").strip() for name in ("rule", "where", "page", "reason")}
    try:
        if args.unused:
            return unused()
        if not asked["rule"] or not asked["where"]:
            message = f'Name the rule and the place: make accept rule=nested-cards where="#answers" reason="...". {what_there_is([*in_the_diff(), *on_the_pages()])}'
            raise Refusal(message)
        return accept(**asked)
    except (Refusal, AcceptedError) as problem:
        print(problem)
        print("Nothing was accepted." if not args.unused else "Fix that first.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
