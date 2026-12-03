#!/usr/bin/env bash
# External Terminal: commit kickoff 314 (eval prompt/kb/skill CRUD notes)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

chmod +x scripts/commit_session_peel_314.sh

git add \
  aiPlat-platform/apps/eval/api/prompt_eval.py \
  aiPlat-platform/apps/eval/api/kb_eval.py \
  aiPlat-platform/apps/eval/api/skill_evals.py \
  aiPlat-core/core/tests/unit/test_harness/test_eval_prompt_kb_skill_crud_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-eval-prompt-kb-skill-crud-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_314.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 314 eval prompt/kb/skill CRUD notes

Wire note_external_resume on prompt_eval test-case CRUD,
kb_eval sample create/delete, and skill_evals suite/job mutates.
EOF
)"
git status -sb
git log -1 --oneline
