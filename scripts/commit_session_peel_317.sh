#!/usr/bin/env bash
# External Terminal: commit kickoff 317 (creds/vars delete + wiki proposal)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

chmod +x scripts/commit_session_peel_317.sh

git add \
  aiPlat-core/core/api/routers/credentials.py \
  aiPlat-core/core/api/routers/variables.py \
  aiPlat-core/core/api/routers/wiki.py \
  aiPlat-core/core/tests/unit/test_harness/test_creds_vars_wiki_proposal_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-creds-vars-wiki-proposal-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_317.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 317 creds/vars/wiki proposal notes

Wire note_external_resume on credentials/variables delete and
wiki pages-all/cleanup/proposals/atomize/suggestion accept|reject.
EOF
)"
git status -sb
git log -1 --oneline
