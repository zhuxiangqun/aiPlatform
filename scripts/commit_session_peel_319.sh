#!/usr/bin/env bash
# External Terminal: commit kickoff 319 (wiki ontology evolve/repair/generate)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

chmod +x scripts/commit_session_peel_319.sh

# wiki.py 已含 319+320 接线；本 commit 带上全部接线 + 319 收据；320 收据/STATUS bump 见 commit_320
git add \
  aiPlat-core/core/api/routers/wiki.py \
  aiPlat-core/core/tests/unit/test_harness/test_wiki_ontology_evolve_repair_session_note.py \
  aiPlat-core/core/tests/unit/test_harness/test_wiki_import_convert_batch_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-wiki-ontology-evolve-repair-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-wiki-import-convert-batch-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_319.sh \
  scripts/commit_session_peel_320.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 319 wiki ontology evolve/repair notes

Wire note_external_resume on ontology generate/evolve/repair,
rebuild, suggestions.generate, and import/convert/batch family
(320 receipt/STATUS bump in next commit).
EOF
)"
git status -sb
git log -1 --oneline
