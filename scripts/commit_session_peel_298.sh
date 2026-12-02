#!/usr/bin/env bash
# External Terminal: commit kickoff 298 (builder runtime/fix/deploy Session notes)
# chmod before final git add so +x is included (avoids empty mode-only follow-up commit).
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- scripts/commit_session_peel_297.sh 2>/dev/null || true

chmod +x scripts/commit_session_peel_298.sh

git add \
  aiPlat-platform/api/routers/builder.py \
  aiPlat-core/core/tests/unit/test_harness/test_builder_runtime_fix_deploy_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-builder-runtime-fix-deploy-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_298.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 298 builder runtime/fix/deploy notes

Wire note_external_resume on execute_skill, evidence_metrics, rebuild,
fix, resume, test, regenerate, fix_from_report, locate/hypotheses/
run_report, artifact/export/deploy/sign, runtime launch/stop/smoke/
real_tests/auto_repair, and agent_insights.refresh.
EOF
)"
git status -sb
git log -1 --oneline
