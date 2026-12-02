#!/usr/bin/env bash
# External Terminal: commit kickoff 301 (object-type + onboarding set_* + ops schema)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- scripts/commit_session_peel_300.sh 2>/dev/null || true

chmod +x scripts/commit_session_peel_301.sh

git add \
  aiPlat-platform/apps/fde/api/object_type_publish_routes.py \
  aiPlat-platform/apps/fde/api/ops_console_routes.py \
  aiPlat-platform/api/routers/onboarding.py \
  aiPlat-core/core/tests/unit/test_harness/test_object_type_onboarding_set_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-object-type-onboarding-set-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_301.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 301 object-type + onboarding set notes

Wire note_external_resume on object-type draft/transition/bulk,
ops-console schema save, and onboarding set_* success paths
(default_llm/autosmoke/exec_backend/trusted_keys/context/strong_gate).
EOF
)"
git status -sb
git log -1 --oneline
