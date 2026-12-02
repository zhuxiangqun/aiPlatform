#!/usr/bin/env bash
# External Terminal: commit kickoff 307 (eval.store gates + graph acl preview)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- scripts/commit_session_peel_306.sh 2>/dev/null || true

chmod +x scripts/commit_session_peel_307.sh

git add \
  aiPlat-platform/apps/eval/api/store_api.py \
  aiPlat-platform/apps/fde/api/action_routes.py \
  aiPlat-core/core/tests/unit/test_harness/test_eval_store_gates_acl_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-eval-store-gates-acl-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_307.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 307 eval.store gates + acl preview notes

Wire note_external_resume on eval.store gate-e5/preannotate/adjudicate/
lock-v0/gate-g2a/g2c-retest/g2c-report/reports.compare and graph ACL preview.
EOF
)"
git status -sb
git log -1 --oneline
