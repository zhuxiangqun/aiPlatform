#!/usr/bin/env bash
# External Terminal: commit kickoff 299 (builder upload + fde bootstrap + generate_skill_key)
# chmod before git add so +x is staged. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- scripts/commit_session_peel_298.sh 2>/dev/null || true

chmod +x scripts/commit_session_peel_299.sh

git add \
  aiPlat-platform/api/routers/builder.py \
  aiPlat-platform/api/routers/onboarding.py \
  aiPlat-platform/apps/fde/api/fde_bootstrap.py \
  aiPlat-core/core/tests/unit/test_harness/test_builder_upload_fde_bootstrap_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-builder-upload-fde-bootstrap-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_299.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 299 builder upload + fde bootstrap notes

Wire note_external_resume on builder files upload, fde bootstrap
test_data/all, and onboarding generate_skill_key (non set_*).
EOF
)"
git status -sb
git log -1 --oneline
