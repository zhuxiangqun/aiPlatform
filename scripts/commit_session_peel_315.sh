#!/usr/bin/env bash
# External Terminal: commit kickoff 315 (memory mutates + plugins.upsert)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

chmod +x scripts/commit_session_peel_315.sh

git add \
  aiPlat-core/core/api/routers/memory.py \
  aiPlat-core/core/api/routers/plugins.py \
  aiPlat-core/core/tests/unit/test_harness/test_memory_plugins_mutate_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-memory-plugins-mutate-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_315.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 315 memory/plugins mutate notes

Wire note_external_resume on memory session/message/pin/longterm/
semantic mutates and plugins.upsert.
EOF
)"
git status -sb
git log -1 --oneline
