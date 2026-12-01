---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q1_REDIS_FORCE_MIN_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: Q1——生产 profile 强制 Redis session lease（fail-closed）
scope_in: lease_backend 生产强制；ALLOW_FILE 豁免；production_depth 检查；夹具
scope_out: Redis Cluster；不宣称 Q1 达标
owner: 朱向群
version: 1.0
---

# Phase Q1-redis-force-min 启动纪要

## 1. 本切片
`AIPLAT_PROFILE=production` → `lease_backend()==redis`；连不上 fail-closed。

## 2. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
