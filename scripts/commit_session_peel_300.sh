#!/usr/bin/env bash
# External Terminal: commit kickoff 300 (fde manuals/delivery-plan/adjudicate/scenario create)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- scripts/commit_session_peel_299.sh 2>/dev/null || true

chmod +x scripts/commit_session_peel_300.sh

git add \
  aiPlat-platform/apps/fde/api/fde_manuals.py \
  aiPlat-platform/apps/fde/api/fde_delivery_plan.py \
  aiPlat-platform/apps/fde/api/source_policy_routes.py \
  aiPlat-platform/apps/fde/api/scenario_routes.py \
  aiPlat-core/core/tests/unit/test_harness/test_fde_manual_plan_scenario_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-fde-manual-plan-scenario-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_300.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 300 fde manuals/plan/scenario notes

Wire note_external_resume on fde manuals create/update/status,
delivery-plan refresh/patch_step, source_policy adjudicate, and
scenarios.create.
EOF
)"
git status -sb
git log -1 --oneline
