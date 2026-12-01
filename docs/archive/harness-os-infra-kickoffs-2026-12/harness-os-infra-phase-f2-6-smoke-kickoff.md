---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_6_SMOKE_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: F2-6——harness/smoke 迁出至 core/apps/ops/smoke（运维自测面）
scope_in: e2e/autoscheduler/fixtures → apps/ops/smoke；harness shim；生产 caller 改 canonical
scope_out: 不宣称 Q3 达标；不改 smoke 语义；不迁 deployment/canary
owner: 朱向群
version: 1.0
---

# Phase F2-6 启动纪要 — smoke → apps/ops/smoke

> 规划：Phase F2。前置：F2-1..5。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `harness/smoke` → `core/apps/ops/smoke` |
| 理由 | 生产自测属运维面，非机制内核；F1 候选 keep-observe→relocate |
| 兼容 | `harness/smoke` 薄 re-export shim |
| 生产 | facade / diagnostics / integration.graph → canonical |

**验收**：shim + canonical import；autosmoke / e2e dispatch 夹具绿。

## 2. 非本切片

- `deployment/` / `canary/` / `document/` 迁出  
- apps.yaml 新增独立产品模块（仍归 ops 服务树）  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
