#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."

step() { printf '\n==> %s\n' "$1"; }

step "git repository"
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git init -b main
fi
git config core.hooksPath .githooks
chmod +x .githooks/* .claude/hooks/* scripts/*.sh

step "backend dependencies"
(cd backend && uv sync --locked)

step "FastAPI's own skill, linked from the installed version"
(cd .claude/skills && ln -sfn ../../backend/.venv/lib/python3.*/site-packages/fastapi/.agents/skills/fastapi fastapi)

step "frontend dependencies"
(cd frontend && pnpm install --frozen-lockfile)

step "browser for end-to-end tests"
(cd frontend && pnpm exec playwright install --only-shell chromium)

step "ports and database for this folder"
uv run --no-project --python 3.13 python scripts/environment.py

step "database"
if (cd backend && uv run --locked python ../scripts/db.py ensure); then
  (cd backend && uv run --locked alembic upgrade head)
else
  echo "Postgres is not available yet. Start Docker, then run: make migrate"
fi

step "API types"
make -s api-types

if ! git rev-parse --verify -q HEAD >/dev/null; then
  step "first commit"
  git add -A
  git commit --no-verify -q -m "Start from the overflowstack template"
  echo "Created the first commit on $(git branch --show-current)."
fi

if git remote get-url origin 2>/dev/null | grep -q github.com; then
  step "GitHub merge rule"
  bash scripts/github_ruleset.sh || echo "Could not create the merge rule. See the message above."
else
  printf '\nNo GitHub remote yet. After you add one, run: bash scripts/github_ruleset.sh\n'
fi

step "first check run (also warms the caches, so later runs take seconds)"
if make -s verify-fast; then
  printf '\nSetup finished. Run `make doctor`, then `make verify`.\n'
else
  printf '\nSetup finished, but the quick checks failed. Read the messages above, then run: make verify-fast\n'
  exit 1
fi
