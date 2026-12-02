#!/usr/bin/env bash
# External Terminal: commit kickoff 310 (link-builder/extract/fact/gold)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- scripts/commit_session_peel_309.sh 2>/dev/null || true

chmod +x scripts/commit_session_peel_310.sh

git add \
  aiPlat-platform/apps/fde/api/fde_delivery_pipeline.py \
  aiPlat-platform/apps/fde/api/extraction_routes.py \
  aiPlat-platform/apps/fde/api/fact_state_routes.py \
  aiPlat-platform/apps/fde/api/knowledge_gold_eval_routes.py \
  aiPlat-core/core/tests/unit/test_harness/test_fde_link_extract_fact_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-fde-link-extract-fact-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_310.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 310 link-builder/extract/fact notes

Wire note_external_resume on delivery link-builder, extraction
arbitration decide/rag/throttle, fact-state validate/gate, and
knowledge-gold product llm-judge.
EOF
)"
git status -sb
git log -1 --oneline
