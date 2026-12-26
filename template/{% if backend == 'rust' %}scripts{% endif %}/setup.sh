#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.cargo/bin:$PATH"

TOOLS=(
  "sqlx sqlx-cli@0.9.1"
  "cargo-nextest cargo-nextest@0.9.154"
  "cargo-shear cargo-shear@1.14.1"
  "cargo-deny cargo-deny@0.22.3"
)

if [ -f backend/hax.toml ]; then
  TOOLS+=("cargo-hax cargo-hax@0.5.1")
fi

step() { printf '\n==> %s\n' "$1"; }

step "git repository"
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git init -b main
fi
git config core.hooksPath .githooks
chmod +x .githooks/* .claude/hooks/* scripts/*.sh

step "Rust"
if ! command -v cargo >/dev/null; then
  echo "Rust is not installed. Install it from https://rustup.rs, then run: make setup"
  exit 1
fi
cargo --version

step "Rust tools"
for tool in "${TOOLS[@]}"; do
  read -r program package <<<"$tool"
  if command -v "$program" >/dev/null; then
    echo "$program is already installed"
  elif command -v cargo-binstall >/dev/null; then
    cargo binstall --no-confirm "$package"
  else
    cargo install --locked "$package"
  fi
done

step "the checks themselves"
cargo build --locked --manifest-path scripts/Cargo.toml

step "frontend dependencies"
(cd frontend && pnpm install --frozen-lockfile)

step "backend dependencies"
(cd backend && cargo fetch --locked)

step "browser for end-to-end tests"
(cd frontend && pnpm exec playwright install --only-shell chromium)

if [ -f backend/hax.toml ]; then
  step "Lean, for the proofs"
  if [ ! -x "$HOME/.elan/bin/elan" ] && ! command -v elan >/dev/null; then
    curl -sSfL https://elan.lean-lang.org/elan-init.sh | sh -s -- -y --default-toolchain none
  fi
  make -s proofs
fi

step "ports and database for this folder"
make -s environment

step "database"
make -s migrate || echo "Postgres is not available yet. Start Docker, then run: make migrate"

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
