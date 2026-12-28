from __future__ import annotations

import subprocess
from pathlib import Path

SAMPLE_PLURAL = "notes"
SOURCES = (
    Path("backend/app/features") / SAMPLE_PLURAL,
    Path("frontend/src/features") / SAMPLE_PLURAL,
    Path("frontend/src/routes") / f"{SAMPLE_PLURAL}.tsx",
    Path("frontend/e2e") / f"{SAMPLE_PLURAL}.spec.ts",
)
SKIPPED = {"__pycache__", ".DS_Store"}


def is_sample(path: str) -> bool:
    return any(Path(path).is_relative_to(source) for source in SOURCES) and not SKIPPED & set(Path(path).parts)


def sample_note(changed: list[str]) -> str:
    return (
        "the sample feature changed. New features are copied from this, "
        "so make sure that every new feature should have the change: " + ", ".join(sorted(changed))
    )


def lines_of(root: Path, *args: str) -> list[str]:
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    return done.stdout.splitlines() if done.returncode == 0 else []


def changed_since_first_commit(root: Path) -> list[str]:
    if lines_of(root, "rev-parse", "--is-shallow-repository") != ["false"]:
        return []
    where = ["--", *map(str, SOURCES)]
    first = [commit for commit in lines_of(root, "rev-list", "--max-parents=0", "HEAD") if lines_of(root, "ls-tree", "-r", commit, *where)]
    added = lines_of(root, "ls-files", "--others", "--exclude-standard", *where)
    changes = [[*lines_of(root, "diff", "--name-only", "--no-renames", commit, *where), *added] for commit in first]
    return [path for path in min(changes, key=len, default=[]) if is_sample(path)]
