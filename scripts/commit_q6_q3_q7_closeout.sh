#!/usr/bin/env bash
# External Terminal: Q6 exec_drivers removed + TTFT APM + F5 mid + Q7 coord gate
set -euo pipefail
cd "$(dirname "$0")/.."
chmod +x scripts/commit_q6_q3_q7_closeout.sh

export PYTHONPATH=aiPlat-core:aiPlat-infra${PYTHONPATH:+:$PYTHONPATH}
python3 scripts/check_legacy_exec_drivers.py
python3 scripts/check_f1_harness_residual.py --fail-on-unlisted
python3 -m pytest \
  aiPlat-core/core/tests/unit/test_harness/test_q6_exec_drivers_removed.py \
  aiPlat-core/core/tests/unit/test_harness/test_q6_exec_backend_harness_home.py \
  aiPlat-core/core/tests/unit/test_harness/test_q6_exec_backend_infra_default.py \
  aiPlat-core/core/tests/unit/test_harness/test_q6_production_forbid_depth.py \
  aiPlat-core/core/tests/unit/test_harness/test_q6_ttft_apm_min.py \
  aiPlat-core/core/tests/unit/test_harness/test_q7_coordinator_gold_path.py \
  aiPlat-core/core/tests/unit/test_harness/test_q7_gold_gate_min.py \
  -q --tb=short

# Deletions: pathspecs may be gone from the tree; -u stages tracked removals.
git add -u -- \
  aiPlat-core/core/apps/exec_drivers \
  aiPlat-core/core/tests/unit/test_exec_drivers \
  || true
git add \
  aiPlat-core/core/harness/execution/exec_backend.py \
  aiPlat-core/core/harness/execution/exec_adapter.py \
  aiPlat-core/core/harness/observability/production_depth.py \
  aiPlat-core/core/apps/tools/code.py \
  aiPlat-core/core/api/facades/security_facade.py \
  aiPlat-core/core/engine/skills/security_evidence/handler.py \
  aiPlat-core/core/apps/agents/subagent/coordinator.py \
  aiPlat-core/core/tests/unit/test_harness/test_q6_exec_drivers_removed.py \
  aiPlat-core/core/tests/unit/test_harness/test_q6_exec_backend_harness_home.py \
  aiPlat-core/core/tests/unit/test_harness/test_q6_exec_backend_infra_default.py \
  aiPlat-core/core/tests/unit/test_harness/test_q6_production_forbid_depth.py \
  aiPlat-core/core/tests/unit/test_harness/test_q6_ttft_apm_min.py \
  aiPlat-core/core/tests/unit/test_harness/test_q7_coordinator_gold_path.py \
  tests/constitution/test_core_internal_boundaries.py \
  scripts/baselines/legacy_exec_driver_callers.txt \
  scripts/baselines/legacy_exec_driver_direct_imports.txt \
  scripts/baselines/legacy_exec_registry_imports.txt \
  scripts/check_legacy_exec_drivers.py \
  scripts/commit_q6_q3_q7_closeout.sh \
  docs/archive/harness-os-infra-kickoffs-2026-12/ \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  docs/architecture/plans/harness-os-infra-phase-f5-keep-observe-notes.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  AIPLAT_CAPABILITIES.md \
  aiPlat-core/core/capability_registry.yaml \
  scripts/code_doc_map.yaml

git status -sb
git commit -m "$(cat <<'EOF'
feat(q6/q3/q7): remove exec_drivers, TTFT APM, coord gold gate

Delete apps/exec_drivers; TTFT emits APM JSONL/EventBus.
F5 mid-season §91h snapshot; coordinator asserts Q7 gold path.
EOF
)"
git status -sb
git log -1 --oneline
