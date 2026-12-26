from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TEMPLATE = REPO / "template"
GIT_IDENTITY = {
    "GIT_AUTHOR_NAME": "template-test",
    "GIT_AUTHOR_EMAIL": "template-test@example.invalid",
    "GIT_COMMITTER_NAME": "template-test",
    "GIT_COMMITTER_EMAIL": "template-test@example.invalid",
}
CARGO_BIN = Path.home() / ".cargo" / "bin"


def environment(extra: dict[str, str] | None = None) -> dict[str, str]:
    path = f"{CARGO_BIN}{os.pathsep}{os.environ['PATH']}"
    return {**os.environ, "PATH": path, **GIT_IDENTITY, **(extra or {})}


def is_rust(project: Path) -> bool:
    return (project / "backend" / "Cargo.toml").is_file()


def script(project: Path, name: str) -> list[str]:
    if is_rust(project):
        return ["cargo", "run", "--quiet", "--locked", "--manifest-path", "scripts/Cargo.toml", "--", name]
    return [sys.executable, f"scripts/{name}.py"]


def run(
    command: list[str],
    cwd: Path,
    env: dict[str, str] | None = None,
    stdin: str | None = None,
    timeout: int = 1800,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=cwd,
        env=environment(env),
        input=stdin,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def must(command: list[str], cwd: Path, env: dict[str, str] | None = None) -> str:
    done = run(command, cwd, env)
    if done.returncode != 0:
        message = f"{' '.join(command)} failed in {cwd}:\n{done.stdout}\n{done.stderr}"
        raise SystemExit(message)
    return done.stdout


def copier_copy(
    source: Path, destination: Path, name: str = "Canary App", ref: str | None = None, backend: str = "python", proofs: bool = False
) -> None:
    command = ["uvx", "copier", "copy", "--defaults", "--data", f"project_name={name}", "--data", f"backend={backend}"]
    if proofs:
        command += ["--data", "proofs=true"]
    if ref:
        command += ["--vcs-ref", ref]
    must([*command, str(source), str(destination)], REPO)


def generate(destination: Path, install: bool = True, backend: str = "python", proofs: bool = False) -> Path:
    if destination.exists():
        shutil.rmtree(destination)
    copier_copy(TEMPLATE.parent, destination, backend=backend, proofs=proofs)
    must(["git", "init", "-q", "-b", "main"], destination)
    must(["git", "config", "core.hooksPath", ".githooks"], destination)
    if install:
        if is_rust(destination):
            must(["cargo", "fetch", "--locked", "--quiet"], destination / "backend")
        else:
            must(["uv", "sync", "--locked", "--quiet"], destination / "backend")
        must(["pnpm", "install", "--frozen-lockfile", "--silent"], destination / "frontend")
    must(script(destination, "environment"), destination)
    must(["git", "add", "-A"], destination)
    must(["git", "commit", "-q", "--no-verify", "-m", "generated"], destination)
    return destination


def reset(project: Path) -> None:
    must(["git", "reset", "-q", "--hard", "HEAD"], project)
    must(["git", "clean", "-fdq"], project)


def make_stub(folder: Path, verify_exit: int) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    real = shutil.which("make") or "/usr/bin/make"
    stub = folder / "make"
    stub.write_text(
        "#!/bin/bash\n"
        'if [[ " $* " == *" verify-fast "* ]]; then\n'
        f'  echo called >> "{folder}/calls"\n'
        '  echo "FAIL   backend-lint"\n'
        f"  exit {verify_exit}\n"
        "fi\n"
        f'exec "{real}" "$@"\n'
    )
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    return folder


def hook(project: Path, name: str, payload: dict[str, object], path_prefix: Path | None = None) -> subprocess.CompletedProcess[str]:
    env = {"CLAUDE_PROJECT_DIR": str(project)}
    if path_prefix:
        env["PATH"] = f"{path_prefix}{os.pathsep}{CARGO_BIN}{os.pathsep}{os.environ['PATH']}"
    return run([str(project / ".claude" / "hooks" / name)], project, env, stdin=json.dumps(payload), timeout=300)
