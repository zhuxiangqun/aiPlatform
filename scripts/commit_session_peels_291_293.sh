#!/usr/bin/env bash
# External Terminal: single commit for kickoffs 291–293 (STATUS already at 293)
set -euo pipefail
cd "$(dirname "$0")/.."

git add \
  aiPlat-platform/api/routers/workflows.py \
  aiPlat-platform/api/routers/builder.py \
  aiPlat-platform/api/routers/apps.py \
  aiPlat-platform/api/routers/kb_integration.py \
  aiPlat-platform/api/routers/delivery_reports.py \
  aiPlat-platform/api/routers/onboarding.py \
  aiPlat-platform/api/routers/gate_policies.py \
  aiPlat-core/core/tests/unit/test_harness/test_workflows_builder_apps_session_note.py \
  aiPlat-core/core/tests/unit/test_harness/test_onboarding_builder_gate_session_note.py \
  aiPlat-core/core/tests/unit/test_harness/test_builder_teams_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-workflows-builder-apps-kb-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-onboarding-builder-gate-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-builder-teams-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_291.sh \
  scripts/commit_session_peel_292.sh \
  scripts/commit_session_peels_291_292.sh \
  scripts/commit_session_peels_291_293.sh

chmod +x scripts/commit_session_peel_291.sh scripts/commit_session_peel_292.sh \
  scripts/commit_session_peels_291_292.sh scripts/commit_session_peels_291_293.sh
git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoffs 291–293 workflows/onboarding/teams notes

291: workflows CRUD/toggle/sign, builder sessions create/chat, apps
create/delete/register, kb.slack, delivery archive.
292: onboarding non-set_*, builder projects create/delete, gate delete.
293: builder teams create/update/delete/dialog/dedupe/run.
Q4 remains 达标 (physical dual-machine out of hard gate).
EOF
)"
git status -sb
git log -1 --oneline
