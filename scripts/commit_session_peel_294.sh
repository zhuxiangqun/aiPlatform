#!/usr/bin/env bash
# External Terminal: commit kickoff 294 (org + team-harness Session notes)
# Also resets leftover chmod noise on older peel scripts if present.
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- \
  scripts/commit_session_peel_291.sh \
  scripts/commit_session_peel_292.sh \
  scripts/commit_session_peels_291_292.sh \
  scripts/commit_session_peels_291_293.sh 2>/dev/null || true

git add \
  aiPlat-platform/apps/org/api/routes.py \
  aiPlat-platform/api/routers/builder.py \
  aiPlat-core/core/tests/unit/test_harness/test_org_builder_harness_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-org-builder-harness-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_294.sh \
  scripts/commit_session_peel_chmod_fix.sh

chmod +x scripts/commit_session_peel_294.sh scripts/commit_session_peel_chmod_fix.sh
git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 294 org + team-harness notes

Wire note_external_resume on org goals status/fleet, conflict probe,
value baseline, domain-packs install, signoff progress, approvals
auto-pass, skill draft create; builder team-harness push/export_seed.
Fix export_seed missing return after note wiring.
EOF
)"
git status -sb
git log -1 --oneline
