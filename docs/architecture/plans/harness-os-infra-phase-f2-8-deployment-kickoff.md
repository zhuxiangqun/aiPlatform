---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_8_DEPLOYMENT_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: F2-8——harness/deployment 迁出至 core/apps/ops/deployment
scope_in: canary/deploy_engine/git_pusher → apps/ops/deployment；harness shim；生产 caller 改 canonical
scope_out: 不宣称 Q3 达标；不迁 harness/canary 包；不改部署语义
owner: 朱向群
version: 1.0
---

# Phase F2-8 启动纪要 — deployment → apps/ops/deployment

> 规划：Phase F2。前置：F2-1..7。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `harness/deployment` → `core/apps/ops/deployment` |
| 理由 | 自主部署/灰度/Git 推送属运维面；与 F2-6 smoke 同树 |
| 兼容 | `harness/deployment` 薄 re-export shim |
| 生产 | facade / evo_compute / optimization → canonical |

**验收**：shim + canonical import；chaos/wiring/evo 相关夹具绿。

## 2. 非本切片

- `document/` 整包迁出  
- `harness/canary/`（escalation/recommendation）另项  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
