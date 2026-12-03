---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q7_DUAL_BRAIN_HOST_MIN_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q7——双 brain host_id 独立生子 + list_brain_hosts
scope_in: spawn/summary stamp host_id；list_brain_hosts；resume view brain_hosts
scope_out: 物理双机进程；不宣称 Q7 达标
owner: 朱向群
version: 1.0
---

# Phase Q7-dual-brain-host-min

## 1. 本切片
两 `AIPLAT_HOST_ID`（brain-a / brain-b）对同一父 session 独立 spawn+summary；`assert_q7_gold_path` 仍过；`list_brain_hosts` 返回两 host。

## 2. 证据
- `test_q7_dual_brain_host_min.py`
- `session_events.list_brain_hosts` / `core_facade.list_brain_hosts`

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
