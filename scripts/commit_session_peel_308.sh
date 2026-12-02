#!/usr/bin/env bash
# External Terminal: commit kickoff 308 (fde customers/feedback/freeze/ingest/…)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- scripts/commit_session_peel_307.sh 2>/dev/null || true

chmod +x scripts/commit_session_peel_308.sh

git add \
  aiPlat-platform/apps/fde/api/fde.py \
  aiPlat-core/core/tests/unit/test_harness/test_fde_customer_feedback_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-fde-customer-feedback-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_308.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 308 fde customer/feedback notes

Wire note_external_resume on fde customers CRUD/switch, clarify/feedback,
freeze/ingest/poc/collect, skills.install, branches.delete, voice.brainstorm.
EOF
)"
git status -sb
git log -1 --oneline
