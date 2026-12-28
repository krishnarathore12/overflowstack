#!/bin/bash
set -u
INPUT=$(cat)
ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
SESSION=$(jq -r '.session_id // empty' <<<"$INPUT" 2>/dev/null)
[ -z "$SESSION" ] || { mkdir -p "$ROOT/.verify" && printf '%s\n' "$SESSION" >"$ROOT/.verify/hooks-session"; } 2>/dev/null
FILE=$(jq -r '.tool_input.file_path // empty' <<<"$INPUT")
[ -n "$FILE" ] && [ -f "$FILE" ] || exit 0
REL="${FILE#"$ROOT"/}"

report() {
  {
    echo "$1 in $REL:"
    printf '%s\n' "$2" | head -n 30
    echo "Fix the code itself. Do not add a suppression comment and do not loosen the lint configuration. If the rule is wrong for this case, stop and tell the user."
  } >&2
  exit 2
}

compare_with_baseline() {
  cd "$ROOT" || exit 0
  OUT=$(uv run --quiet --no-project --python 3.13 python scripts/baseline.py check "$2" "$FILE" 2>&1) || report "$1" "$OUT"
}

check_design_system() {
  if [ -f "$ROOT/baseline.json" ]; then
    compare_with_baseline "Design system problems" frontend-design
    return 0
  fi
  cd "$ROOT/frontend" || exit 0
  PATH="$PWD/node_modules/.bin:$PATH"
  SCRIPT=$(jq -r '.scripts["design-system"] // empty' package.json)
  [ -n "$SCRIPT" ] || return 0
  OUT=$(sh -c "$SCRIPT \"\$1\"" design-system "$FILE" 2>&1) || report "Design system problems" "$OUT"
}

case "$REL" in
  backend/migrations/*)
    exit 0
    ;;
  backend/*.py | scripts/*.py)
    cd "$ROOT/backend" || exit 0
    uv run --no-sync --quiet ruff format --quiet "$FILE" >/dev/null 2>&1
    uv run --no-sync --quiet ruff check --fix --quiet "$FILE" >/dev/null 2>&1
    if [ -f "$ROOT/baseline.json" ]; then
      compare_with_baseline "Lint errors" backend-lint
      compare_with_baseline "Comments" no-comments-python
      exit 0
    fi
    OUT=$(uv run --no-sync --quiet ruff check --output-format=concise "$FILE" 2>&1) || report "Lint errors" "$OUT"
    OUT=$(uv run --no-sync --quiet python ../scripts/no_comments.py "$FILE" 2>&1) || report "Comments" "$OUT"
    ;;
  backend/crates/*.rs | scripts/src/*.rs)
    PATH="$HOME/.cargo/bin:$PATH"
    cd "$ROOT/backend" || exit 0
    OUT=$(rustfmt --edition 2024 "$FILE" 2>&1) || report "Syntax errors" "$OUT"
    OUT=$(../frontend/node_modules/@ast-grep/cli/ast-grep scan --config sgconfig.yml "$FILE" 2>&1) || report "Comments" "$OUT"
    ;;
  frontend/src/lib/api/schema.d.ts)
    exit 0
    ;;
  frontend/src/components/ui/* | frontend/src/*.css)
    check_design_system
    ;;
  frontend/*.ts | frontend/*.tsx)
    cd "$ROOT/frontend" || exit 0
    PATH="$PWD/node_modules/.bin:$PATH"
    prettier --write --log-level=silent "$FILE" >/dev/null 2>&1
    if [ -f "$ROOT/baseline.json" ]; then
      compare_with_baseline "Lint errors" frontend-lint
      compare_with_baseline "Comments" no-comments-typescript
      compare_with_baseline "Design problems" frontend-design
      exit 0
    fi
    OUT=$(sh -c "$(jq -r '.scripts.lint' package.json) \"\$1\"" lint "$FILE" 2>&1) || report "Lint errors" "$OUT"
    OUT=$(sh -c "$(jq -r '.scripts["no-comments"]' package.json) \"\$1\"" no-comments "$FILE" 2>&1) || report "Comments" "$OUT"
    OUT=$(sh -c "$(jq -r '.scripts["design-rules"]' package.json) \"\$1\"" design-rules "$FILE" 2>&1) || report "Design problems" "$OUT"
    OUT=$(sh -c "$(jq -r '.scripts["design-scan"]' package.json) \"\$1\"" design-scan "$FILE" 2>&1) || report "Design problems" "$OUT"
    case "$REL" in
      frontend/src/components/patterns/* | frontend/src/components/design-guide.tsx)
        check_design_system
        ;;
    esac
    ;;
esac
exit 0
