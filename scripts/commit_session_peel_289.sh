#!/usr/bin/env bash
# External Terminal: commit kickoff 289 (conversations/policy/quota Session notes + Q4达标 carve-out)
set -euo pipefail
cd "$(dirname "$0")/.."

git add \
  aiPlat-platform/api/routers/conversations.py \
  aiPlat-platform/api/routers/policy.py \
  aiPlat-platform/api/routers/quota.py \
  aiPlat-platform/api/routers/tenant_policies.py \
  aiPlat-core/core/tests/unit/test_harness/test_conversations_policy_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-conversations-policy-quota-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_289.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 289 conversations/policy/quota notes; Q4达标

Wire note_external_resume on conversations create/scope/query/stream,
policy snapshot/managed, quota snapshot, tenant_policies upsert.
Mark Q4达标 for criteria ①–④ + dual-home-min; physical dual-machine
remains out of acceptance hard gate.
EOF
)"
git status -sb
git log -1 --oneline
