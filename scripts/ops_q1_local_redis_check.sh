#!/usr/bin/env bash
# Q1 local-redis-min：本机 ephemeral redis-server 验真租约。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="${ROOT}/aiPlat-core:${ROOT}/aiPlat-infra:${PYTHONPATH:-}"
export AIPLAT_HOST_ID="${AIPLAT_HOST_ID:-dev-$(hostname -s 2>/dev/null || hostname)}"
if ! command -v redis-server >/dev/null; then
  echo "SKIP: redis-server not installed"
  exit 0
fi
python3 -m pytest aiPlat-core/core/tests/unit/test_harness/test_q1_local_redis_min.py -v --tb=short
echo "OK — local redis lease verified (Cluster still pending)"
