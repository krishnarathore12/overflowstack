#!/bin/bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

refuse() {
  echo "$1"
  shift
  printf '%s\n' "$@" | head -n 15 | sed 's/^/  /'
  echo "The checks read the files in this folder, so they would not be checking what you $VERB."
}

DRAFT_BRIEFS=':(top,exclude,glob)design/*/brief.md'

differs() {
  git diff --name-only -- . "$DRAFT_BRIEFS"
  git ls-files --others --exclude-standard -- . "$DRAFT_BRIEFS"
}

if [ "${1:-}" = "--staged" ]; then
  VERB=commit
  FILES=$(differs)
  if [ -n "$FILES" ]; then
    refuse "Not committed: these files differ from what is staged." "$FILES"
    echo "What to do: stage them with \`git add -A\`. To leave them out, run \`git stash push --keep-index --include-untracked\`, commit, then \`git stash pop\`."
    exit 1
  fi
  exit 0
fi

VERB=push
HEAD_COMMIT=$(git rev-parse HEAD)
PUSHES_CODE=0
while read -r LOCAL_REF LOCAL_SHA _; do
  [[ "$LOCAL_SHA" =~ ^0+$ ]] && continue
  COMMIT=$(git rev-parse "$LOCAL_SHA^{commit}")
  if [[ "$LOCAL_REF" == refs/tags/* ]] && [ -n "$(git branch -r --contains "$COMMIT")" ]; then
    continue
  fi
  PUSHES_CODE=1
  if [ "$COMMIT" != "$HEAD_COMMIT" ]; then
    refuse "Not pushed: $LOCAL_REF is not the commit that is checked out." "$COMMIT"
    echo "What to do: check it out first, then push."
    exit 1
  fi
done
[ "$PUSHES_CODE" = 1 ] || exit 3
FILES=$(git diff --name-only HEAD && git ls-files --others --exclude-standard)
if [ -n "$FILES" ]; then
  refuse "Not pushed: these files are not committed." "$FILES"
  echo "What to do: commit them, or set them aside with \`git stash push --include-untracked\`, push, then \`git stash pop\`."
  exit 1
fi
