#!/usr/bin/env bash
# External Terminal: commit kickoff 313 (jobs update/delete + ontology validate)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

chmod +x scripts/commit_session_peel_313.sh

git add \
  aiPlat-core/core/api/routers/jobs.py \
  aiPlat-platform/apps/ontology_editor/api/view_crud.py \
  aiPlat-platform/apps/ontology_editor/api/governance_crud.py \
  aiPlat-core/core/tests/unit/test_harness/test_jobs_update_delete_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-jobs-ont-validate-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_313.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 313 jobs/ontology validate notes

Wire note_external_resume on jobs update/delete/dlq.delete,
ontology view.validate, and governance validate-mappings.
EOF
)"
git status -sb
git log -1 --oneline
