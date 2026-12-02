#!/usr/bin/env bash
# External Terminal: commit kickoff 306 (graph/gov/prompt_templates/eval/playbook)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- scripts/commit_session_peel_305.sh 2>/dev/null || true

chmod +x scripts/commit_session_peel_306.sh

git add \
  aiPlat-platform/apps/fde/api/action_routes.py \
  aiPlat-platform/apps/prompt/api/prompt_templates.py \
  aiPlat-platform/apps/eval/api/store_api.py \
  aiPlat-platform/apps/misc/api/playbook.py \
  aiPlat-core/core/tests/unit/test_harness/test_graph_gov_prompt_eval_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-graph-gov-prompt-eval-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_306.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 306 graph/gov/prompt/eval notes

Wire note_external_resume on graph.entities.create, governance
locate/fetch/write-preview, prompt.templates seed/release/auto-optimize/delete,
eval.store create_set/task/bootstrap/calibrate, and playbook.manifest.
EOF
)"
git status -sb
git log -1 --oneline
