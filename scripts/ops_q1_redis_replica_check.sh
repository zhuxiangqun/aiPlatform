#!/usr/bin/env bash
# Q1 redis-replica-min：本机 3 主+3 副本 Cluster 租约冒烟（缺 redis 则 skip）。
# 非目标：不宣称跨机生产 HA；不宣称 Q1 达标。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="${ROOT}/aiPlat-core:${ROOT}/aiPlat-infra${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m pytest \
  aiPlat-core/core/tests/unit/test_harness/test_q1_redis_replica_min.py \
  -q --tb=short -m integration
