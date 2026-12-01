---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q4_DUAL_HOME_MIN_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: Q4——双 AIPLAT_HOME + 双 HOST_ID + 共享 Redis（同机模拟跨机）
scope_in: test_session_q4_dual_home_min；spawn 双进程
scope_out: 第二台物理机；Cluster；不宣称 Q4 达标
owner: 朱向群
version: 1.0
---

# Phase Q4-dual-home-min 启动纪要

host-a 持锁 → host-b 冲突 → a 释放 → b 获锁（共享 ephemeral Redis）。

## 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
