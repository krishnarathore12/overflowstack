from __future__ import annotations

import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
OPENAPI = BACKEND / "openapi.json"
TYPES = FRONTEND / "src" / "lib" / "api" / "schema.d.ts"
GENERATOR = FRONTEND / "node_modules" / ".bin" / "openapi-typescript"
RENDER = "import sys; from app.openapi import render; sys.stdout.write(render())"


def generate(command: list[str], cwd: Path) -> str:
    done = subprocess.run(command, cwd=cwd, capture_output=True, text=True, check=False)
    if done.returncode != 0:
        message = f"could not regenerate the API contract: {' '.join(command)}\n{done.stdout}{done.stderr}"
        raise RuntimeError(message)
    return done.stdout


def document_from_code() -> str:
    return generate(["uv", "run", "--locked", "python", "-c", RENDER], BACKEND)


def types_from_document() -> str:
    with tempfile.TemporaryDirectory() as scratch:
        target = Path(scratch) / "schema.d.ts"
        generate([str(GENERATOR), str(OPENAPI), "-o", str(target)], FRONTEND)
        return target.read_text(encoding="utf-8")


def same(path: Path, fresh: str) -> bool:
    return path.exists() and path.read_text(encoding="utf-8") == fresh


def main() -> int:
    with ThreadPoolExecutor(max_workers=2) as pool:
        document = pool.submit(document_from_code)
        types = pool.submit(types_from_document)
        try:
            fresh = {OPENAPI: document.result(), TYPES: types.result()}
        except RuntimeError as failure:
            print(failure)
            return 1
    stale = [path for path, text in fresh.items() if not same(path, text)]
    for path in stale:
        print(f"out of date: {path.relative_to(ROOT)}")
    if stale:
        print("The backend API and the frontend types disagree. Run `make api-types`.")
        return 1
    print("API contract is up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
