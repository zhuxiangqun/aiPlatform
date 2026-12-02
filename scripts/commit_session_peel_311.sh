#!/usr/bin/env bash
# External Terminal: commit kickoff 311 (qac/audit/confidence)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout -- scripts/commit_session_peel_310.sh 2>/dev/null || true

chmod +x scripts/commit_session_peel_311.sh

# Drop stale short-name kickoff / duplicate test (superseded by fde-qac-… names)
git rm -f --ignore-unmatch \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-qac-audit-confidence-session-note-kickoff.md \
  aiPlat-core/core/tests/unit/test_harness/test_qac_audit_confidence_session_note.py \
  2>/dev/null || true

git add \
  aiPlat-platform/apps/fde/api/query_abstain_citations_routes.py \
  aiPlat-platform/apps/fde/api/record_semantics_routes.py \
  aiPlat-platform/apps/fde/api/unified_audit_routes.py \
  aiPlat-platform/apps/fde/api/confidence_calibration_routes.py \
  aiPlat-core/core/tests/unit/test_harness/test_fde_qac_audit_confidence_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-fde-qac-audit-confidence-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_311.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 311 qac/audit/confidence notes

Wire note_external_resume on query-abstain product paths,
record-semantics.validate, unified-audit append/materialize, and
confidence validate/resolve.
EOF
)"
git status -sb
git log -1 --oneline
