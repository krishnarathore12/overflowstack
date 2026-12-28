#!/bin/bash
set -u
INPUT=$(cat)
ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
SESSION=$(jq -r '.session_id // empty' <<<"$INPUT" 2>/dev/null)
[ -z "$SESSION" ] || { mkdir -p "$ROOT/.verify" && printf '%s\n' "$SESSION" >"$ROOT/.verify/hooks-session"; } 2>/dev/null
cd "$ROOT" || exit 0
mkdir -p .verify
make -s fingerprint >.verify/session-baseline 2>/dev/null

LAST="No verification has been recorded yet."
if [ -f .verify/last.json ]; then
  LAST=$(jq -r '"Last recorded run: \(.mode), \(if .ok then "passed" else "FAILED" end), finished \(.finished)."' .verify/last.json 2>/dev/null)
fi

DESIGN=""
if [ "$(jq -r '.design // empty' app.json 2>/dev/null)" = none ]; then
  DESIGN="The design system is not approved yet (app.json has \"design\": \"none\"). Build it with the design-system skill and get the user's approval before building any screen."
fi

CONTEXT=$(printf '%s\n%s\n\n%s\n%s\n%s' \
  "This project's commands, generated from its Makefile:" \
  "$(make -s help 2>/dev/null)" \
  "The project's rules are enforced by the checks behind \`make verify-fast\`; each failure message states what to do." \
  "$LAST" \
  "$DESIGN")
jq -n --arg c "$CONTEXT" '{hookSpecificOutput: {hookEventName: "SessionStart", additionalContext: $c}}'
exit 0
