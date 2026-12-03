#!/usr/bin/env bash
# Q2 ci-host-min：在 CI runner（或本机模拟 CI）跑真杀 hand 验收。
# 用法：AIPLAT_Q2_CI_HOST=1 bash scripts/ops_q2_ci_host_check.sh
# 非目标：不替代专用自托管物理机；不宣称 Q2 达标。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="${ROOT}/aiPlat-core:${ROOT}/aiPlat-infra:${PYTHONPATH:-}"
export AIPLAT_HOST_ID="${AIPLAT_HOST_ID:-ci-$(hostname -s 2>/dev/null || hostname)}"
export AIPLAT_Q2_CI_HOST=1
export AIPLAT_EXEC_BACKEND=embedded
unset AIPLAT_EXEC_FIXTURE || true
echo "Q2 ci-host-min host_id=${AIPLAT_HOST_ID}"
python3 -m pytest \
  aiPlat-core/core/tests/unit/test_harness/test_q2_ci_host_min.py \
  -v --tb=short -m ci_host
echo "OK — CI host verified (dedicated physical host still pending for Q2 达标)"
