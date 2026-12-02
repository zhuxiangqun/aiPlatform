#!/usr/bin/env bash
# One-shot: commit outstanding harness-os-infra Session peels 275–283.
# Run outside wedged Cursor shells:  bash scripts/commit_session_peels_275_282.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ -f .git/index.lock ]]; then
  echo "WARN: removing stale .git/index.lock"
  rm -f .git/index.lock
fi

echo "HEAD=$(git rev-parse --short HEAD)"
git status -sb | head -60

git add \
  aiPlat-core/core/api/routers/ \
  aiPlat-core/core/tests/unit/test_harness/test_*session_note.py \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/ \
  scripts/commit_session_peels_275_282.sh

git commit -m "$(cat <<'EOF'
harness-os-infra: kickoffs 275-283 Session notes (core mutate peel)

default-path note_external_resume on remaining core HTTP mutate surfaces; Q4 still partial.
EOF
)"

echo "NEW_HEAD=$(git rev-parse --short HEAD)"
git status -sb | head -20
