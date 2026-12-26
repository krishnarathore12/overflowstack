from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = ROOT / "app.json"
KEY = "design"
NOT_APPROVED = "none"
VALUES = (NOT_APPROVED, "approved", "stock")
SAMPLE_FEATURE = "notes"
BUILD_IT_FIRST = (
    "Build the design system first with the design-system skill, and show it to the user. "
    "The user approves it with `make design-approved`, or with `make design-approved stock=1` "
    "for the plain shadcn look."
)


class DesignSettingError(Exception):
    pass


def read_settings() -> dict[str, object]:
    if not SETTINGS.exists():
        return {}
    try:
        settings = json.loads(SETTINGS.read_text())
    except ValueError as broken:
        message = f"app.json is not valid JSON ({broken}). Fix it, then run the command again."
        raise DesignSettingError(message) from broken
    if not isinstance(settings, dict):
        message = 'app.json must hold a JSON object, such as {"name": "My App"}.'
        raise DesignSettingError(message)
    return settings


def design_state() -> str | None:
    settings = read_settings()
    if KEY not in settings:
        return None
    value = settings[KEY]
    if value not in VALUES:
        shown = ", ".join(f'"{known}"' for known in VALUES)
        message = (
            f'app.json has "{KEY}": {json.dumps(value)}, which is not a known value. '
            f"Use one of {shown}: the user sets it with `make design-approved` or `make design-approved stock=1`."
        )
        raise DesignSettingError(message)
    return str(value)


def approve(*, stock: bool) -> int:
    value = "stock" if stock else "approved"
    try:
        settings = read_settings()
    except DesignSettingError as problem:
        print(problem)
        return 1
    if settings.get(KEY) == value:
        print(f'app.json already has "{KEY}": "{value}".')
        return 0
    settings[KEY] = value
    SETTINGS.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    look = "the plain shadcn look" if stock else "the design system"
    print(f'Recorded in app.json: "{KEY}": "{value}". The user approved {look}, so `make feature` works now.')
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Record that the user approved the design system.")
    parser.add_argument("--stock", action="store_true", help="Keep the plain shadcn look on purpose.")
    args = parser.parse_args()
    return approve(stock=args.stock)


if __name__ == "__main__":
    sys.exit(main())
