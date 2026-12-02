#!/usr/bin/env bash
# External Terminal: commit kickoff 297 (builder import/merge/modules/migration/release Session notes)
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- scripts/commit_session_peel_296.sh 2>/dev/null || true

git add \
  aiPlat-platform/api/routers/builder.py \
  aiPlat-core/core/tests/unit/test_harness/test_builder_merge_module_release_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-builder-merge-module-release-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_297.sh

chmod +x scripts/commit_session_peel_297.sh
git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 297 builder merge/module/release notes

Wire note_external_resume on builder import_repo, merge preview/apply,
analyze_impact, modules create/import/cross-impact/orchestrate,
migration preview/apply/rollback, and release canary/full/rollback.
EOF
)"
git status -sb
git log -1 --oneline
