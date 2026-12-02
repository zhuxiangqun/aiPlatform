#!/usr/bin/env bash
# External Terminal: commit kickoff 292 (onboarding/builder/gate Session notes)
# Run AFTER 291 is committed if both are pending.
set -euo pipefail
cd "$(dirname "$0")/.."

git add \
  aiPlat-platform/api/routers/onboarding.py \
  aiPlat-platform/api/routers/builder.py \
  aiPlat-platform/api/routers/gate_policies.py \
  aiPlat-core/core/tests/unit/test_harness/test_onboarding_builder_gate_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-onboarding-builder-gate-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_292.sh

chmod +x scripts/commit_session_peel_292.sh
git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 292 onboarding/builder/gate notes

Wire note_external_resume on onboarding init_tenant/secrets_migrate/
progress/tools_connect/agent_create/activate, builder projects
create/delete, and gate_policies.delete. Skip onboarding set_*.
EOF
)"
git status -sb
git log -1 --oneline
