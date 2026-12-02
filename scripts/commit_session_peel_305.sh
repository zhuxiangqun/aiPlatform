#!/usr/bin/env bash
# External Terminal: commit kickoff 305 (prompt.app CRUD + builder batch-delete)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- scripts/commit_session_peel_304.sh 2>/dev/null || true

chmod +x scripts/commit_session_peel_305.sh

git add \
  aiPlat-platform/apps/prompt/api/prompt_app.py \
  aiPlat-platform/api/routers/builder.py \
  aiPlat-core/core/tests/unit/test_harness/test_prompt_app_batch_delete_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-prompt-app-batch-delete-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_305.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 305 prompt.app + batch-delete notes

Wire note_external_resume on prompt.app template/category/instance
CRUD, seed/optimize/sign, and builder projects batch-delete.
EOF
)"
git status -sb
git log -1 --oneline
