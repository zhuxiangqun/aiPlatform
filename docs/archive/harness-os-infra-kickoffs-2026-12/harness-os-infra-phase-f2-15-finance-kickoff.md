---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_15_FINANCE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-15——harness/finance 迁出至 core/apps/value（Value 产品面）
scope_in: value_calculator → apps/value；harness shim；facade/evo/agents caller 改 canonical
scope_out: 不宣称 Q3 达标；不迁 practice/arena/decision_shadow；不改 ROI 语义
owner: 朱向群
version: 1.0
---

# Phase F2-15 启动纪要 — finance → apps/value

> 规划：Phase F2 keep-observe 续。前置：F2-1..14 + F3 + F5-min + G-panel-ui-min。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `harness/finance/value_calculator.py` → `core/apps/value/` |
| 理由 | Value 已在 `apps.yaml` + `platform/apps/value`；计量属产品应用面，非机制内核；F1 `keep-observe`→relocate |
| 兼容 | `harness/finance` 薄 re-export shim |
| 生产 | CoreFacade / evo_compute / kpi·strategy agents / 单测 → canonical |

**验收**：shim + canonical import；`get_value_calculator` 经 `core.apps.value`；相关单测绿。

## 2. 非本切片

- `practice/` / `arena/` / `decision_shadow/` 迁出  
- Value REST 语义变更 / 新端点  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
