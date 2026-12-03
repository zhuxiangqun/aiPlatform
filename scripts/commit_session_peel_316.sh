#!/usr/bin/env bash
# External Terminal: commit kickoff 316 (wiki/kb/adapter delete notes)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

chmod +x scripts/commit_session_peel_316.sh

git add \
  aiPlat-core/core/api/routers/wiki.py \
  aiPlat-core/core/api/routers/knowledge.py \
  aiPlat-core/core/api/routers/adapters.py \
  aiPlat-core/core/tests/unit/test_harness/test_wiki_kb_adapter_delete_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-wiki-kb-adapter-delete-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_316.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 316 wiki/kb/adapter session notes

Wire note_external_resume on wiki pages/collections/ingest/
curate/evolve/fts, knowledge deletes, and adapters delete/models.
EOF
)"
git status -sb
git log -1 --oneline
