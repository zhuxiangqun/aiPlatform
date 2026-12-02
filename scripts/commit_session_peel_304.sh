#!/usr/bin/env bash
# External Terminal: commit kickoff 304 (workbench/value/learning/browser/owl)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- scripts/commit_session_peel_303.sh 2>/dev/null || true

chmod +x scripts/commit_session_peel_304.sh

git add \
  aiPlat-platform/apps/workbench/api/workbench.py \
  aiPlat-platform/apps/value/api/value.py \
  aiPlat-platform/apps/value/api/roles.py \
  aiPlat-platform/apps/learning/api/learning_misc.py \
  aiPlat-platform/apps/misc/api/browser_test.py \
  aiPlat-platform/apps/fde/api/action_routes.py \
  aiPlat-core/core/tests/unit/test_harness/test_workbench_value_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-workbench-value-learning-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_304.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 304 workbench/value/learning notes

Wire note_external_resume on workbench task/spec mutates, value
goals delete/source and role agent update, learning artifact
status and rollout delete, browser upload-cases, and owl review.
EOF
)"
git status -sb
git log -1 --oneline
