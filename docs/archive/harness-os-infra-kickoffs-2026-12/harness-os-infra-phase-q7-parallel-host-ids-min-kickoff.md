---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q7_PARALLEL_HOST_IDS_MIN_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q7——execute_parallel(host_ids) 透传多 brain stamp
scope_in: SubagentCoordinator.execute_single(host_id) / execute_parallel(host_ids)；夹具
scope_out: 物理双机进程；不宣称 Q7 达标
owner: 朱向群
version: 1.0
---

# Phase Q7-parallel-host-ids-min

## 1. 本切片
`execute_parallel(..., host_ids=[a,b])` 与 names 对齐透传 `spawn_child_session(host_id=…)`；结果 `host_id` 可区分；父 `list_brain_hosts` 聚合两 host；金路径仍过。

## 2. 证据
- `test_q7_parallel_host_ids_min.py`
- `coordinator.execute_single(host_id=)` / `execute_parallel(host_ids=)`

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
