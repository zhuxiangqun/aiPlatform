#!/usr/bin/env bash
# External Terminal: drop leftover executable-bit noise on peel commit scripts
set -euo pipefail
cd "$(dirname "$0")/.."
git checkout -- \
  scripts/commit_session_peel_291.sh \
  scripts/commit_session_peel_292.sh \
  scripts/commit_session_peels_291_292.sh \
  scripts/commit_session_peels_291_293.sh 2>/dev/null || true
git status -sb
