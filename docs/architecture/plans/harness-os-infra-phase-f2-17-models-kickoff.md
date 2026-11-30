---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_17_MODELS_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-17——harness/models（spec_lifecycle）迁出至 core/apps/workbench
scope_in: spec_lifecycle → apps/workbench；harness shim；facade/evo/pipeline/learning caller 改 canonical
scope_out: 不宣称 Q3 达标；不迁 practice/decision_shadow；不改 Spec 状态机语义
owner: 朱向群
version: 1.0
---

# Phase F2-17 启动纪要 — models/spec_lifecycle → apps/workbench

> 规划：Phase F2 keep-observe 续。前置：F2-16 arena→eval。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `harness/models/spec_lifecycle.py` → `core/apps/workbench/` |
| 理由 | Spec 工作台状态机属 Workbench 产品面（`apps.yaml` workbench）；非机制内核；F1 `keep-observe`→relocate |
| 兼容 | `harness/models` 薄 re-export shim |
| 生产 | CoreFacade / pipeline_engine / evo_compute / feedback_radar → canonical |

**验收**：shim + canonical import；`get_spec_lifecycle` 经 `core.apps.workbench`；相关 import 冒烟绿。

## 2. 非本切片

- `practice/` / `decision_shadow/` / `actions/` 迁出  
- Workbench REST 语义变更  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
