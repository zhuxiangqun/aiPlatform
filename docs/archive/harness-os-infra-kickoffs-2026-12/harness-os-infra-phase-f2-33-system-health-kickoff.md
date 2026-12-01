---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_33_SYSTEM_HEALTH_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-33——evaluation 厚包子模块：system_health → apps/evaluation
scope_in: system_health 迁出；harness shim；diagnostics/eval_metrics/knowledge callers canonical
scope_out: 不宣称 Q3 达标；不整包迁 harness/evaluation
owner: 朱向群
version: 1.0
---

# Phase F2-33 启动纪要 — system_health → apps/evaluation

> 规划：F2-22 厚包「按子模块立项」；F2-28 已迁 self_heal_gate。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `system_health.py` → `core/apps/evaluation/` |
| 理由 | SystemHealth Index 属 Eval/健康产品面；与 self_heal 同包 |
| 兼容 | `harness/evaluation/system_health` 薄 shim |
| 生产 | diagnostics / eval_metrics / ontology_audit / staleness / config_drift → canonical |

**验收**：`from core.apps.evaluation.system_health import SystemHealthCalculator`；shim 兼容；相关单测绿。

## 2. 非本切片

- policy / config_drift_detector / 其余辅助模块  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
