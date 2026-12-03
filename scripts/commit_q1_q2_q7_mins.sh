#!/usr/bin/env bash
# External Terminal: Q1 redis-replica-min + Q2 ci-host-min + Q7 gold-gate-min
# Usage: bash scripts/commit_q1_q2_q7_mins.sh
set -euo pipefail
cd "$(dirname "$0")/.."

chmod +x \
  scripts/ops_q1_redis_replica_check.sh \
  scripts/ops_q2_ci_host_check.sh \
  scripts/commit_q1_q2_q7_mins.sh

export PYTHONPATH=aiPlat-core:aiPlat-infra${PYTHONPATH:+:$PYTHONPATH}
python3 -m py_compile \
  aiPlat-core/core/harness/execution/session_events.py \
  aiPlat-core/core/api/core_facade.py
python3 -m pytest \
  aiPlat-core/core/tests/unit/test_harness/test_q7_gold_gate_min.py \
  -q --tb=short

git add \
  aiPlat-core/core/harness/execution/session_events.py \
  aiPlat-core/core/api/core_facade.py \
  aiPlat-core/core/tests/unit/test_harness/test_q1_redis_replica_min.py \
  aiPlat-core/core/tests/unit/test_harness/test_q2_ci_host_min.py \
  aiPlat-core/core/tests/unit/test_harness/test_q7_gold_gate_min.py \
  aiPlat-core/pyproject.toml \
  scripts/ops_q1_redis_replica_check.sh \
  scripts/ops_q2_ci_host_check.sh \
  .github/workflows/q2-ci-host.yml \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-q1-redis-replica-min-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-q2-ci-host-min-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-q7-gold-gate-min-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  AIPLAT_CAPABILITIES.md \
  aiPlat-core/core/capability_registry.yaml \
  docs/reference/matrix/capability-impact-matrix.md \
  scripts/commit_q1_q2_q7_mins.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(q1/q2/q7): redis-replica, ci-host, gold-gate mins

Q1: 3master+3replica local Cluster lease fixture.
Q2: CI runner kill-hand path + workflow.
Q7: assert_q7_gold_path hard gate (shared never passes).
EOF
)"
git status -sb
git log -1 --oneline
