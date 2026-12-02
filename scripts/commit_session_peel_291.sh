#!/usr/bin/env bash
# External Terminal: commit kickoff 291 (workflows/builder/apps/kb Session notes)
set -euo pipefail
cd "$(dirname "$0")/.."

git add \
  aiPlat-platform/api/routers/workflows.py \
  aiPlat-platform/api/routers/builder.py \
  aiPlat-platform/api/routers/apps.py \
  aiPlat-platform/api/routers/kb_integration.py \
  aiPlat-platform/api/routers/delivery_reports.py \
  aiPlat-core/core/tests/unit/test_harness/test_workflows_builder_apps_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-workflows-builder-apps-kb-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_291.sh

chmod +x scripts/commit_session_peel_291.sh
git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 291 workflows/builder/apps/kb notes

Wire note_external_resume on workflows create/update/delete/toggle/sign,
builder sessions create/chat, apps create/delete/register-from-studio,
kb.slack.query, and delivery.kb_health.archive. Q4 remains 达标.
EOF
)"
git status -sb
git log -1 --oneline
