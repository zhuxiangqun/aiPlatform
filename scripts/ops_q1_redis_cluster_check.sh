#!/usr/bin/env bash
# Q1 redis-cluster-min：本机 3 节点 Cluster 租约冒烟（缺 redis 则非 0 退出说明依赖）。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="${ROOT}/aiPlat-core:${ROOT}/aiPlat-infra${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m pytest \
  aiPlat-core/core/tests/unit/test_harness/test_q1_redis_cluster_min.py \
  -q --tb=short
