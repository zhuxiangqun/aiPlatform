#!/usr/bin/env bash
# External Terminal: commit kickoff 296 (builder HITL + confirm/start/approve/reject/rollback Session notes)
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- scripts/commit_session_peel_295.sh 2>/dev/null || true

git add \
  aiPlat-platform/api/routers/builder.py \
  aiPlat-core/core/tests/unit/test_harness/test_builder_hitl_confirm_rollback_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-builder-hitl-confirm-rollback-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_296.sh

chmod +x scripts/commit_session_peel_296.sh
git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 296 builder HITL confirm/rollback notes

Wire note_external_resume on builder sessions confirm and
architecture/test-plan approve/reject; projects confirm,
confirm_and_build, start, approve, reject, rollback, rollback_prd.
EOF
)"
git status -sb
git log -1 --oneline
