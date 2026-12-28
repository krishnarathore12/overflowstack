#!/bin/bash
set -u
INPUT=$(cat)
ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
SESSION=$(jq -r '.session_id // empty' <<<"$INPUT" 2>/dev/null)
[ -z "$SESSION" ] || { mkdir -p "$ROOT/.verify" && printf '%s\n' "$SESSION" >"$ROOT/.verify/hooks-session"; } 2>/dev/null
cd "$ROOT" || exit 0
MAX_BLOCKS=4
STATE=.verify
mkdir -p "$STATE"

say() { jq -n --arg m "$1" '{systemMessage: $m}'; }

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  say "overflowstack: this folder is not a git repository yet, so nothing was verified. Run: make setup"
  exit 0
fi

FP=$(make -s fingerprint 2>/dev/null)
if [ -n "$FP" ]; then
  for KNOWN in green session-baseline; do
    if [ "$FP" = "$(cat "$STATE/$KNOWN" 2>/dev/null)" ]; then
      rm -f "$STATE/stop-blocks"
      exit 0
    fi
  done
  if [ "$FP" = "$(cat "$STATE/unverified" 2>/dev/null)" ]; then
    say "overflowstack: the working tree is still NOT verified. Run: make verify-fast"
    exit 0
  fi
fi

[ "$(jq -r '.stop_hook_active // false' <<<"$INPUT")" = "true" ] || rm -f "$STATE/stop-blocks"

if OUT=$(make -s verify-fast 2>&1); then
  rm -f "$STATE/stop-blocks" "$STATE/unverified"
  exit 0
fi

N=$(($(cat "$STATE/stop-blocks" 2>/dev/null || echo 0) + 1))
echo "$N" >"$STATE/stop-blocks"
if [ "$N" -gt "$MAX_BLOCKS" ]; then
  rm -f "$STATE/stop-blocks"
  make -s fingerprint >"$STATE/unverified" 2>/dev/null
  say "overflowstack: verify-fast is still failing after $MAX_BLOCKS forced retries. This work is NOT verified. Run: make verify-fast"
  exit 0
fi

REASON=$(printf '%s\n\n%s\n\n%s' \
  "Verification failed (attempt $N of $MAX_BLOCKS): \`make verify-fast\` exited non-zero, so the work is not finished." \
  "$(printf '%s\n' "$OUT" | tail -n 60)" \
  "Fix the source code, then stop again. Do not weaken a check: no skipped or deleted tests, no suppression comments, no looser thresholds or configuration. If you believe a test or a check is itself wrong, stop and say so, and explain why, instead of working around it.")
jq -n --arg r "$REASON" '{decision: "block", reason: $r}'
exit 0
