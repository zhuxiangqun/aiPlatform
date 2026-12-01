---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_38_EVAL_VALUE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-38——evaluation 厚包子模块：constraint/adoption/business_value/agent_config_diff → apps/evaluation
scope_in: 四文件迁出；harness shim；server/diagnostics/agents/org_harness_metrics canonical
scope_out: 不宣称 Q3 达标；不整包迁 harness/evaluation
owner: 朱向群
version: 1.0
---

# Phase F2-38 启动纪要 — eval constraint/value cluster → apps/evaluation

> 规划：F2-37 已迁 gates 簇；本切片迁约束校验与业务价值/采纳指标簇。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `constraint_validator` + `adoption_metrics` + `business_value` + `agent_config_diff` → `apps/evaluation` |
| 理由 | 约束扫描、采纳指标、续约价值与 Agent 配置 diff 属 Eval/治理产品面 |
| 兼容 | harness 对应薄 shim |
| 生产 | server / diagnostics / agents / org_harness_metrics / human_feedback → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- adversarial_test_suite / ab_optimizer / graph_diff / drift_detector / skill_exporter 等  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
