#!/usr/bin/env bash
# External Terminal: commit kickoff 295 (org ontology/skills/interfaces/channels/events/connectors + builder friction notes)
# Also resets leftover chmod noise on older peel scripts if present.
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- \
  scripts/commit_session_peel_294.sh \
  scripts/commit_session_peel_chmod_fix.sh 2>/dev/null || true

git add \
  aiPlat-platform/apps/org/api/routes.py \
  aiPlat-platform/api/routers/builder.py \
  aiPlat-core/core/tests/unit/test_harness/test_org_ontology_builder_friction_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-org-ontology-builder-friction-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_295.sh

chmod +x scripts/commit_session_peel_295.sh
git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 295 org ontology + builder friction notes

Wire note_external_resume on org ontology archive_cold/gap_drafts,
skill draft bundle/approve/reject, interfaces.materialize, feishu
events, events.preview, connectors fetch/write_preview; builder
projects chat/recommend_team/update_prd/friction_share and
authz_pilot_approve.
EOF
)"
git status -sb
git log -1 --oneline
