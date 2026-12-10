---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_1_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: F2 首项——根 team_* 收敛到 harness/team/（consolidate，非大爆炸）
scope_in: team 包出生、旧路径 shim、生产 caller 改 canonical、F1 候选表勾销
scope_out: 不删 shim；不迁 evolution_engine/integration；不宣称 Q3 达标；不大改 harness/index.md
owner: 朱向群
version: 1.0
---

# Phase F2-1 启动纪要 — team_* consolidate

> 规划：[`harness-os-infra-managed-agents.md`](../../architecture/plans/harness-os-infra-managed-agents.md) Phase F2。  
> 前置：F1 allowlist 归档；ADR：[`ADR-HARNESS-TEAM-PACKAGE-2026-11-30`](../../architecture/decisions/ADR-HARNESS-TEAM-PACKAGE-2026-11-30.md)。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | 根 `team_*.py` / `teamai_seed_export.py` → `harness/team/` |
| 模块 | `harness` / `digest` / `friction` / `sources` / `factory_seeds` / `teamai_seed_export` |
| 兼容 | 根路径薄 re-export shim（测试可仍走旧 import） |
| 生产 | CoreFacade / server / handoff / planner / hooks / health → canonical |
| 出生 | `layer_birth_allowlist.yaml` + ADR |

**验收**：`check_layer_birth.py` 通过；team 单元测试绿；非测试 caller ≥1（facade/server）。

## 2. 非本切片

- 删除 shim  
- `evolution_engine.py` / `integration.py` 收敛  
- A2 设备点 move；Q3「达标」

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
