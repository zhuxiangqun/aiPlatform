---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_35_EVAL_POLICY_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-35——evaluation 厚包子模块：policy → apps/evaluation
scope_in: policy + dimensions 迁出；harness shim；integration/tests canonical
scope_out: 不宣称 Q3 达标；不整包迁 harness/evaluation
owner: 朱向群
version: 1.0
---

# Phase F2-35 启动纪要 — evaluation policy → apps/evaluation

> 规划：F2-22 厚包「按子模块立项」；F2-23..34 已迁核心评测/健康子模块。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `policy.py` + `dimensions.py` → `core/apps/evaluation/` |
| 理由 | EvaluationPolicy + ScoringDimensions 属 Eval 产品配置面；dimensions 为 policy 相对依赖 |
| 兼容 | `harness/evaluation/policy` 薄 shim |
| 生产 | harness/integration / 单测 → canonical |

**验收**：`from core.apps.evaluation.policy import EvaluationPolicy, merge_policy`；shim 兼容；单测绿。

## 2. 非本切片

- workbench / auto / 其余辅助模块  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
