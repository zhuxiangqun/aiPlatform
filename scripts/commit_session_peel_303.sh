#!/usr/bin/env bash
# External Terminal: commit kickoff 303 (ontology cases/suggestions + view/maturity/audit + slo)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- scripts/commit_session_peel_302.sh 2>/dev/null || true

chmod +x scripts/commit_session_peel_303.sh

git add \
  aiPlat-platform/apps/fde/api/action_routes.py \
  aiPlat-platform/apps/fde/api/slo_routes.py \
  aiPlat-platform/apps/ontology_editor/api/view_crud.py \
  aiPlat-platform/apps/ontology_editor/api/scenario_crud.py \
  aiPlat-platform/apps/ontology_editor/api/domain_crud.py \
  aiPlat-core/core/tests/unit/test_harness/test_ontology_cases_slo_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-ontology-cases-slo-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_303.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 303 ontology cases/slo notes

Wire note_external_resume on ontology code/schema suggestions,
cases create/feedback, view delete, maturity refresh, rules audit,
and slo evaluate_wiring/sample.
EOF
)"
git status -sb
git log -1 --oneline
