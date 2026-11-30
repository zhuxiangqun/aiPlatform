---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_9_CANARY_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: F2-9——harness/canary 策略包迁出至 core/apps/ops/canary
scope_in: escalation/recommendation → apps/ops/canary；harness shim；生产/夹具改 canonical
scope_out: 不宣称 Q3 达标；不碰 ops/deployment/canary（SkillRouter）；不迁 document/
owner: 朱向群
version: 1.0
---

# Phase F2-9 启动纪要 — canary → apps/ops/canary

> 规划：Phase F2。前置：F2-1..8。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `harness/canary` → `core/apps/ops/canary` |
| 理由 | 升级/推荐纯策略属运维面；与 smoke/deployment 同树 |
| 兼容 | `harness/canary` 薄 re-export shim |
| 生产 | `server.py` / `integration` → canonical |

**验收**：shim + canonical；`test_canary_escalation` / `test_canary_recommendation` 绿。

## 2. 非本切片

- `document/` 整包迁出  
- SkillRouter（`ops/deployment/canary`）改动  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
