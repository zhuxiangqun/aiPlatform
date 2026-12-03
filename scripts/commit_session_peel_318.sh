#!/usr/bin/env bash
# External Terminal: commit kickoff 318 (wiki ontology domain CRUD notes)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

chmod +x scripts/commit_session_peel_318.sh

git add \
  aiPlat-core/core/api/routers/wiki.py \
  aiPlat-core/core/tests/unit/test_harness/test_wiki_ontology_domain_crud_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-wiki-ontology-domain-crud-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_318.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 318 wiki ontology domain CRUD notes

Wire note_external_resume on wiki ontology domain/class/property
CRUD and migrate-classify product mutates.
EOF
)"
git status -sb
git log -1 --oneline
