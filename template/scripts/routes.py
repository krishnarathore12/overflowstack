from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
GENERATOR = FRONTEND / "node_modules" / ".bin" / "tsr"
ROUTES = Path("src/routes")
TREE = Path("src/routeTree.gen.ts")


def contents(folder: Path) -> dict[Path, str]:
    files = [folder / TREE, *(folder / ROUTES).rglob("*.tsx")]
    return {path.relative_to(folder): path.read_text(encoding="utf-8") for path in files if path.is_file()}


def main() -> int:
    if not (FRONTEND / ROUTES).is_dir():
        print("No frontend/src/routes folder, so there is no route tree to check.")
        return 0
    with tempfile.TemporaryDirectory() as scratch:
        copy = Path(scratch)
        shutil.copytree(FRONTEND / ROUTES, copy / ROUTES)
        if (FRONTEND / TREE).is_file():
            shutil.copy(FRONTEND / TREE, copy / TREE)
        done = subprocess.run([str(GENERATOR), "generate"], cwd=copy, capture_output=True, text=True, check=False)
        if done.returncode != 0:
            print(f"Could not generate the route tree:\n{done.stdout}{done.stderr}")
            return 1
        fresh = contents(copy)
    current = contents(FRONTEND)
    stale = sorted(path for path in fresh.keys() | current.keys() if fresh.get(path) != current.get(path))
    for path in stale:
        print(f"out of date: frontend/{path}")
    if stale:
        print("The route tree does not match the files in frontend/src/routes. Run `make routes`.")
        return 1
    print("The route tree is up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
