#!/bin/bash
set -u
cat >/dev/null
ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
cd "$ROOT" || exit 0
mkdir -p .verify
make -s fingerprint >.verify/session-baseline 2>/dev/null

LAST="No verification has been recorded yet."
if [ -f .verify/last.json ]; then
  LAST=$(jq -r '"Last recorded run: \(.mode), \(if .ok then "passed" else "FAILED" end), finished \(.finished)."' .verify/last.json 2>/dev/null)
fi

CONTEXT=$(printf '%s\n%s\n\n%s\n%s' \
  "This project's commands, generated from its Makefile:" \
  "$(make -s help 2>/dev/null)" \
  "The project's rules are enforced by the checks behind \`make verify-fast\`; each failure message states what to do." \
  "$LAST")
jq -n --arg c "$CONTEXT" '{hookSpecificOutput: {hookEventName: "SessionStart", additionalContext: $c}}'
exit 0
