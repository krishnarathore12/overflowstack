from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / ".logs"
DEFAULT_REQUESTS = 20
SHOWN_ELSEWHERE = {"timestamp", "level", "logger", "event", "request_id", "exception"}
REQUEST_FIELDS = ("status", "method", "path", "route", "duration_ms", "queries")
LIBRARY_FRAME = "/site-packages/"
NO_REQUEST = "outside a request"
Line = dict[str, object]


def read_lines(path: Path) -> list[Line]:
    lines: list[Line] = []
    for source in (path.with_name(f"{path.name}.1"), path):
        if not source.is_file():
            continue
        for number, text in enumerate(source.read_text(encoding="utf-8").splitlines()):
            try:
                entry = json.loads(text)
            except ValueError:
                entry = {"event": text}
            if not isinstance(entry, dict):
                entry = {"event": text}
            entry.setdefault("request_id", f"{NO_REQUEST} {source.name}:{number}")
            lines.append(entry)
    return lines


def by_request(lines: list[Line]) -> dict[str, list[Line]]:
    groups: dict[str, list[Line]] = {}
    for line in lines:
        groups.setdefault(str(line["request_id"]), []).append(line)
    return groups


def failed(group: list[Line]) -> bool:
    return any(line.get("level") in {"error", "critical"} for line in group)


def on_route(group: list[Line], route: str) -> bool:
    return any(route in {line.get("route"), line.get("path")} for line in group)


def own_frames(traceback: str) -> list[str]:
    shown: list[str] = []
    keep = True
    hidden = 0
    for text in traceback.splitlines():
        if text.startswith('  File "'):
            keep = LIBRARY_FRAME not in text
            hidden += 0 if keep else 1
        elif not text.startswith("    "):
            keep = True
        if keep:
            shown.append(text)
    return [*shown, f"({hidden} library frames hidden; the full traceback is in the log file)"] if hidden else shown


def describe(line: Line) -> list[str]:
    time = str(line.get("timestamp", ""))[11:23]
    if line.get("event") == "request":
        status, method, path, route, duration, queries = (line.get(name) for name in REQUEST_FIELDS)
        template = f" ({route})" if route not in {None, path} else ""
        return [f"{time} {status} {method} {path}{template} {duration}ms queries={queries}"]
    details = " ".join(f"{key}={value}" for key, value in line.items() if key not in SHOWN_ELSEWHERE)
    head = f"{time} {line.get('level', '')} {line.get('event')} {details}".rstrip()
    return [head, *(f"  {text}" for text in own_frames(str(line.get("exception", ""))))]


def show(groups: dict[str, list[Line]]) -> None:
    for request_id, group in groups.items():
        print(f"[{NO_REQUEST if request_id.startswith(NO_REQUEST) else request_id}]")
        for line in group:
            print("\n".join(f"  {text}" for text in describe(line)))


def main() -> int:
    parser = argparse.ArgumentParser(description="Show what the backend logged, grouped by request.")
    parser.add_argument("--source", default="dev", choices=["dev", "e2e"])
    parser.add_argument("--request", default="", help="Request ID, or the start of one. Comma-separated for several.")
    parser.add_argument("--route", default="", help="Route or path: /api/notes")
    parser.add_argument("--errors", action="store_true", help="Only requests that logged an error.")
    parser.add_argument("--last", type=int, default=DEFAULT_REQUESTS)
    args = parser.parse_args()
    path = LOGS / f"{args.source}.jsonl"
    if not path.is_file():
        print(f"No log yet at {path.relative_to(ROOT)}. `make dev` writes the dev log and the browser tests write the e2e log.")
        return 1
    wanted = tuple(filter(None, args.request.split(",")))
    groups = {
        request_id: group
        for request_id, group in by_request(read_lines(path)).items()
        if (not wanted or request_id.startswith(wanted))
        and (not args.route or on_route(group, args.route))
        and (not args.errors or failed(group))
    }
    if not groups:
        print(f"Nothing in {path.relative_to(ROOT)} matches.")
        return 0
    shown = dict(list(groups.items())[-args.last :])
    show(shown)
    if len(shown) < len(groups):
        print(f"{len(groups) - len(shown)} earlier matches not shown. Add last={len(groups)} to see them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
