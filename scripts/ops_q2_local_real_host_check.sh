#!/usr/bin/env bash
# Q2 local-real-host-min：在本机（开发者电脑）跑真杀 hand 验收。
# 用法：bash scripts/ops_q2_local_real_host_check.sh
# 非目标：不替代 CI runner；不宣称 Q2 达标。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="${ROOT}/aiPlat-core:${ROOT}/aiPlat-infra:${PYTHONPATH:-}"
export AIPLAT_HOST_ID="${AIPLAT_HOST_ID:-dev-$(hostname -s 2>/dev/null || hostname)}"
export AIPLAT_Q2_LOCAL_REAL_HOST=1
export AIPLAT_EXEC_BACKEND=embedded
unset AIPLAT_EXEC_FIXTURE || true
echo "Q2 local-real-host-min host_id=${AIPLAT_HOST_ID}"
python3 -m pytest \
  aiPlat-core/core/tests/unit/test_harness/test_q2_local_real_host_min.py \
  -v --tb=short -m local_real_host
echo "OK — local real host verified (CI real host still pending)"
