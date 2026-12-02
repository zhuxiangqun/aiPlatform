#!/usr/bin/env bash
# External Terminal: commit kickoff 309 (fde assess/sim/handover + wb skill install)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- scripts/commit_session_peel_308.sh 2>/dev/null || true

chmod +x scripts/commit_session_peel_309.sh

git add \
  aiPlat-platform/apps/fde/api/fde.py \
  aiPlat-platform/apps/fde/api/fde_phase4.py \
  aiPlat-platform/apps/workbench/api/workbench.py \
  aiPlat-core/core/tests/unit/test_harness/test_fde_assess_sim_handover_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-fde-assess-sim-handover-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_309.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 309 fde assess/sim/handover notes

Wire note_external_resume on fde profile-assist/assess/sim/security/atomic/
partners/roi, usage-baseline/metric-handover/escort-exit, workbench skill install.
EOF
)"
git status -sb
git log -1 --oneline
