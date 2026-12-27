#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."

NAME="overflowstack-main"

if ! command -v gh >/dev/null; then
  echo "The gh CLI is needed to create the merge rule: https://cli.github.com"
  exit 1
fi

ID=$(gh api "repos/{owner}/{repo}/rulesets" --jq ".[] | select(.name == \"$NAME\") | .id")
if [ -n "$ID" ]; then
  METHOD=PUT TARGET="repos/{owner}/{repo}/rulesets/$ID"
else
  METHOD=POST TARGET="repos/{owner}/{repo}/rulesets"
fi

gh api --method "$METHOD" "$TARGET" --input - <<JSON
{
  "name": "$NAME",
  "target": "branch",
  "enforcement": "active",
  "bypass_actors": [],
  "conditions": { "ref_name": { "include": ["~DEFAULT_BRANCH"], "exclude": [] } },
  "rules": [
    { "type": "deletion" },
    { "type": "non_fast_forward" },
    {
      "type": "pull_request",
      "parameters": {
        "required_approving_review_count": 0,
        "dismiss_stale_reviews_on_push": false,
        "require_code_owner_review": false,
        "require_last_push_approval": false,
        "required_review_thread_resolution": false
      }
    },
    {
      "type": "required_status_checks",
      "parameters": {
        "strict_required_status_checks_policy": true,
        "required_status_checks": [{ "context": "verify" }, { "context": "diff-check" }]
      }
    }
  ]
}
JSON

echo "Merge rule '$NAME' is in place: main needs a pull request, a passing verify job and a passing diff-check job."
