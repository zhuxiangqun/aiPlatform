---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_E_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: Phase E 启动——Brain cattle / Q7 子 session 金路径边界
scope_in: E3 默认独立子 session；shared_session 显式；本切片夹具
scope_out: 不宣称多 worker 生产租约完备；不替代 D-vault
owner: 朱向群
version: 1.0
---

# Phase E 启动纪要 — Brain cattle / Q7

> 规划：[`harness-os-infra-managed-agents.md`](../../architecture/plans/harness-os-infra-managed-agents.md) Phase E。  
> A0-7：默认独立子 session；`shared_session=true` 须显式。

## 1. 本切片（E3 / Q7 金路径）

| 项 | 决议 |
|----|------|
| 默认 | 子 run → **独立** `child_session_id` + parent→child 事件边 |
| 共享 | 仅 `shared_session=True`；**禁止**用共享冒充 Q7 |
| 回父 | `record_child_summary` → 父 session 事件可追溯 |
| 符号 | `spawn_child_session` / `record_child_summary` / `list_session_edges` / `q7_gold_path_satisfied`（内部） |
| 接线 | `SubagentCoordinator.execute_single` 默认走 spawn（非 shared） |

**Q7 金路径（硬）**：父 spawn 独立子 → 子事件可写 → 父得 summary + edges 可查；`shared_session` 路径断言 **不**满足 `q7_gold_path_satisfied`。

## 2. E2 补充（同 host 租约）

| 项 | 落点 |
|----|------|
| 单活 writer | `session_lease.acquire_session_writer`（文件租约 @ `AIPLAT_HOME/session_leases`） |
| 接线 | `resume_session(..., acquire_writer=True)` 默认抢租约；冲突 → `SessionWriterConflict` |
| 测试 | `test_session_lease_e2.py` |

跨机 / Redis 租约仍非本切片。

## 3. 非本切片

- 真实多机 worker 滚动重启 E2E  
- D-vault  

## 4. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
