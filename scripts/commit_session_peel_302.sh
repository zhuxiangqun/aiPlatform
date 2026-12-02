#!/usr/bin/env bash
# External Terminal: commit kickoff 302 (ontology domain/class + finetune datasets/jobs + graph ACL)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- scripts/commit_session_peel_301.sh 2>/dev/null || true

chmod +x scripts/commit_session_peel_302.sh

git add \
  aiPlat-platform/apps/ontology_editor/api/domain_crud.py \
  aiPlat-platform/apps/misc/api/finetune.py \
  aiPlat-platform/apps/fde/api/action_routes.py \
  aiPlat-core/core/tests/unit/test_harness/test_ontology_finetune_acl_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-ontology-finetune-acl-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  docs/reference/research/应用工厂分析报告.md \
  scripts/commit_session_peel_302.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 302 ontology/finetune/acl notes

Wire note_external_resume on ontology domain create/update/delete
and class delete, finetune datasets create/update/delete and jobs
create/cancel, and graph ACL entity/field put/delete.
EOF
)"
git status -sb
git log -1 --oneline
