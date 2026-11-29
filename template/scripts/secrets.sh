#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v gitleaks >/dev/null; then
  echo "gitleaks is not installed, so credentials were NOT scanned. Install it: brew install gitleaks"
  exit 1
fi

if [ "${1:-}" = "--staged" ]; then
  gitleaks git --staged --no-banner --redact
else
  gitleaks git --no-banner --redact
fi
