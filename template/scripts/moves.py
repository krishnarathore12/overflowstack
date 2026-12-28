from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def moved_files(root: Path, base: str) -> dict[str, str]:
    def git(*args: str, index: str = "") -> str:
        env = {**os.environ, **({"GIT_INDEX_FILE": index} if index else {})}
        done = subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, text=True, errors="replace", check=False)
        return done.stdout if done.returncode == 0 else ""

    current = Path(git("rev-parse", "--path-format=absolute", "--git-path", "index").strip())
    with tempfile.TemporaryDirectory() as scratch:
        index = str(Path(scratch) / "index")
        if current.is_file():
            shutil.copyfile(current, index)
        git("add", "--all", "--intent-to-add", ".", index=index)
        listed = git("diff", "--name-status", "-z", "--find-renames", "--diff-filter=R", base, index=index)
    parts = listed.split("\0")
    return {old: new for _, old, new in zip(parts[::3], parts[1::3], parts[2::3], strict=False)}
