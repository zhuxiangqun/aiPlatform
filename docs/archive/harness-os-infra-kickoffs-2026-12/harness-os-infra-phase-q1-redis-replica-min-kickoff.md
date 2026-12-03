---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q1_REDIS_REPLICA_MIN_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q1——本机 3 主+3 副本 Redis Cluster 真租约
scope_in: --cluster-replicas 1；session_lease RedisCluster；夹具
scope_out: 跨机生产拓扑 / 企业 HA；不宣称 Q1 达标
owner: 朱向群
version: 1.0
---

# Phase Q1-redis-replica-min 启动纪要

## 1. 本切片
本机 ephemeral 6 节点（3 主 + 3 副本）Cluster；`session_lease` 走 `RedisCluster` 验 acquire/conflict/release。

## 2. 证据
- `test_q1_redis_replica_min.py`（`-m integration`；无 redis-server 则 skip）
- `scripts/ops_q1_redis_replica_check.sh`

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
