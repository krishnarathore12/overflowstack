from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUIRED_TOOLS = ("git", "make", "uv", "node", "pnpm", "jq", "gitleaks")
HOOK_SCRIPTS = (
    ".claude/hooks/post-edit.sh",
    ".claude/hooks/stop-gate.sh",
    ".claude/hooks/session-start.sh",
    ".githooks/pre-commit",
    ".githooks/pre-push",
)
HOOKS_SESSION = ROOT / ".verify" / "hooks-session"
OK, WARN, FAIL, SKIP = "ok  ", "warn", "FAIL", "skip"
Result = tuple[str, str]


def run(*command: str, cwd: Path = ROOT, timeout: int = 20) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False)
    except (FileNotFoundError, subprocess.TimeoutExpired) as problem:
        return subprocess.CompletedProcess(command, 127, "", str(problem))


def tools() -> Result:
    missing = [tool for tool in REQUIRED_TOOLS if shutil.which(tool) is None]
    if missing:
        return FAIL, f"missing tools: {', '.join(missing)}. Install them (for example `brew install {' '.join(missing)}`)."
    return OK, "required tools are installed"


def git_repository() -> Result:
    if run("git", "rev-parse", "--is-inside-work-tree").returncode != 0:
        return FAIL, "not a git repository. Run `make setup`."
    if run("git", "rev-parse", "--verify", "-q", "HEAD").returncode != 0:
        return FAIL, "no commits yet. Run `make setup`."
    return OK, "git repository with at least one commit"


def git_hooks() -> Result:
    configured = run("git", "config", "--get", "core.hooksPath").stdout.strip()
    if configured != ".githooks":
        return FAIL, "git hooks are not installed. Run `git config core.hooksPath .githooks` (or `make setup`)."
    return OK, "git hooks run verify-fast on commit and verify on push"


def hook_scripts() -> Result:
    broken = [name for name in HOOK_SCRIPTS if not os.access(ROOT / name, os.X_OK)]
    if broken:
        return FAIL, f"hook scripts missing or not executable: {', '.join(broken)}. Run `chmod +x` on them."
    return OK, "hook scripts are present and executable"


def claude_settings() -> Result:
    path = ROOT / ".claude" / "settings.json"
    try:
        hooks = json.loads(path.read_text())["hooks"]
    except (OSError, ValueError, KeyError):
        return FAIL, ".claude/settings.json is missing or does not define hooks."
    absent = [event for event in ("PostToolUse", "Stop", "SessionStart") if event not in hooks]
    if absent:
        return FAIL, f".claude/settings.json has no {', '.join(absent)} hook."
    return OK, "Claude Code hooks are registered"


def claude_session() -> Result:
    session = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not session:
        return SKIP, "this terminal names no Claude Code session, so whether its hooks run was not checked"
    if not HOOKS_SESSION.is_file() or HOOKS_SESSION.read_text().strip() != session:
        return WARN, f"Claude Code's hooks have not run in this session. Ask the user to type `/cd {ROOT}`, or to open a new session here."
    return OK, "Claude Code's hooks run in this session"


def dependencies() -> Result:
    absent = [str(p) for p in ("backend/.venv", "frontend/node_modules") if not (ROOT / p).is_dir()]
    if absent:
        return FAIL, f"dependencies not installed ({', '.join(absent)}). Run `make setup`."
    locked = run("uv", "lock", "--check", cwd=ROOT / "backend", timeout=60)
    if locked.returncode != 0:
        return FAIL, "backend/uv.lock does not match pyproject.toml. Run `make relock`."
    return OK, "dependencies are installed and the backend lockfile matches"


def environment() -> Result:
    if not (ROOT / ".env").is_file() and not os.environ.get("DATABASE_URL"):
        return FAIL, "no .env, so this folder has no database or ports of its own. Run `make setup`."
    return OK, "this folder has its own database address and ports"


def database() -> Result:
    reached = run("uv", "run", "--locked", "python", "../scripts/db.py", "ping", cwd=ROOT / "backend", timeout=30)
    if reached.returncode != 0:
        return FAIL, "Postgres is not answering at DATABASE_URL. Run `make db-up` (needs Docker running)."
    return OK, "Postgres answers at DATABASE_URL"


def conflict_markers() -> Result:
    checked = run(sys.executable, "scripts/structure.py")
    if "merge conflict marker" in checked.stdout:
        return FAIL, "merge conflict markers found. Run `make check name=structure` for the list."
    return OK, "no merge conflict markers"


def baseline() -> Result:
    path = ROOT / "baseline.json"
    if not path.is_file():
        return OK, "every check is strict: there is no baseline of old problems"
    listed = run(sys.executable, "scripts/baseline.py", "debt").stdout.splitlines()
    left = next((line.split(".")[0] for line in reversed(listed) if "old problem" in line), "")
    if not left:
        return FAIL, "baseline.json cannot be read. Restore it from git."
    return OK, f"baseline.json allows {left}, and no new ones. `make debt` lists them"


def merge_rule() -> Result:
    remote = run("git", "remote", "get-url", "origin").stdout.strip()
    if "github.com" not in remote:
        return SKIP, "no GitHub remote yet, so no merge rule to check"
    if shutil.which("gh") is None:
        return SKIP, "the gh CLI is not installed, so the merge rule was not checked"
    listed = run("gh", "api", "repos/{owner}/{repo}/rulesets", "--jq", ".[].name")
    if listed.returncode != 0:
        return FAIL, "could not read the repository rulesets. Your GitHub plan may not offer them for this repository."
    if "overflowstack-main" not in listed.stdout.split():
        return FAIL, "the merge rule is missing, so nothing requires `verify` to pass. Run `bash scripts/github_ruleset.sh`."
    return OK, "GitHub requires a pull request and a passing verify job on main"


CHECKS: tuple[Callable[[], Result], ...] = (
    tools,
    git_repository,
    git_hooks,
    hook_scripts,
    claude_settings,
    claude_session,
    dependencies,
    environment,
    database,
    conflict_markers,
    baseline,
    merge_rule,
)


def main() -> int:
    results = [check() for check in CHECKS]
    for status, message in results:
        print(f"{status}  {message}")
    failed = sum(1 for status, _ in results if status == FAIL)
    if failed:
        print(f"\n{failed} problem(s). The checks are only as strong as this setup.")
        return 1
    warned = any(status == WARN for status, _ in results)
    print("\nSetup is healthy, apart from the warning above." if warned else "\nSetup is healthy.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
