#!/usr/bin/env bash
# External Terminal: Q6 exec-backend harness-home
# chmod before git add. Include facade whitespace cleanup if still dirty.
set -euo pipefail
cd "$(dirname "$0")/.."

chmod +x scripts/commit_q6_exec_backend_harness_home.sh

git add \
  aiPlat-core/core/harness/execution/exec_backend.py \
  aiPlat-core/core/apps/exec_drivers/registry.py \
  aiPlat-core/core/apps/tools/code.py \
  aiPlat-core/core/api/core_facade.py \
  aiPlat-core/core/api/facades/security_facade.py \
  aiPlat-core/core/harness/integration/__init__.py \
  aiPlat-core/core/tests/unit/test_harness/test_q6_exec_backend_harness_home.py \
  aiPlat-core/core/tests/unit/test_harness/test_q6_exec_backend_infra_default.py \
  scripts/baselines/legacy_exec_registry_imports.txt \
  scripts/baselines/legacy_exec_driver_direct_imports.txt \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-q6-exec-backend-harness-home-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  AIPLAT_CAPABILITIES.md \
  aiPlat-core/core/capability_registry.yaml \
  docs/reference/matrix/capability-impact-matrix.md \
  reports/whitepapers/ \
  scripts/commit_q6_exec_backend_harness_home.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(q6): move get_exec_backend to harness home

Parse exec backend in harness without eager legacy drivers;
registry lazy-loads; facade/integration stop importing registry.
EOF
)"
git status -sb
git log -1 --oneline
