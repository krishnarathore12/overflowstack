from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
VERSIONS = "backend/migrations/versions"


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False).stdout


def field(text: str, name: str) -> str:
    found = re.search(rf"^{name}\b[^=]*=\s*[\"']([0-9a-f]+)[\"']", text, flags=re.MULTILINE)
    return found.group(1) if found else ""


def main() -> int:
    parser = argparse.ArgumentParser(description="Lint the SQL of migrations added since a base branch.")
    parser.add_argument("base", nargs="?", default="origin/main")
    args = parser.parse_args()
    print("## Migration safety")
    added = [p for p in git("diff", "--name-only", "--diff-filter=A", args.base, "--", VERSIONS).split() if p.endswith(".py")]
    if not added:
        print("No new migrations in this change.")
        return 0
    texts = [(ROOT / path).read_text() for path in added]
    new_ids = {field(text, "revision") for text in texts}
    parents = {field(text, "down_revision") for text in texts} - new_ids - {""}
    start = parents.pop() if len(parents) == 1 else "base"
    rendered = subprocess.run(
        ["uv", "run", "--locked", "alembic", "upgrade", f"{start}:head", "--sql"],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        check=False,
    )
    if rendered.returncode != 0:
        print("Could not render the new migrations as SQL, so they were not linted.")
        return 0
    print("New migrations: " + ", ".join(Path(p).name for p in added))
    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False) as handle:
        handle.write(rendered.stdout)
    linted = subprocess.run(
        ["npx", "--yes", "squawk-cli", handle.name], capture_output=True, text=True, check=False
    )
    print("```")
    print((linted.stdout + linted.stderr).strip() or "No findings.")
    print("```")
    return 0


if __name__ == "__main__":
    sys.exit(main())
