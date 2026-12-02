#!/usr/bin/env bash
# External Terminal: commit kickoff 290 (channels/apps/gateway/approvals/gate Session notes)
set -euo pipefail
cd "$(dirname "$0")/.."

git add \
  aiPlat-platform/api/routers/channels.py \
  aiPlat-platform/api/routers/apps.py \
  aiPlat-platform/api/routers/gateway.py \
  aiPlat-platform/api/routers/approvals.py \
  aiPlat-platform/api/routers/gate_policies.py \
  aiPlat-core/core/tests/unit/test_harness/test_channels_apps_gateway_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-channels-apps-gateway-gate-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_290.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 290 channels/apps/gateway/gate notes

Wire note_external_resume on channels update/delete, apps chat/hook,
gateway pairings/tokens, approvals unattended attendance/resolve, and
gate_policies bootstrap/upsert/set-default/propose. Q4 remains 达标
with physical dual-machine out of hard gate.
EOF
)"
git status -sb
git log -1 --oneline
