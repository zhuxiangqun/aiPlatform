---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_39_EVAL_ROBUSTNESS_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-39——evaluation 厚包子模块：adversarial/ab_optimizer/drift_detector/graph_diff → apps/evaluation
scope_in: 四文件迁出；harness shim；e2e_verifier/pipeline_eval/loop facade canonical
scope_out: 不宣称 Q3 达标；不整包迁 harness/evaluation
owner: 朱向群
version: 1.0
---

# Phase F2-39 启动纪要 — eval robustness/drift cluster → apps/evaluation

> 规划：F2-38 已迁 constraint/value 簇；本切片迁对抗鲁棒、A/B 优化与漂移/图差异簇。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `adversarial_test_suite` + `ab_optimizer` + `drift_detector` + `graph_diff` → `apps/evaluation` |
| 理由 | 认知鲁棒评测、评测 A/B、质量漂移与代码图差异属 Eval 产品面 |
| 兼容 | harness 对应薄 shim |
| 生产 | e2e_verifier / pipeline_eval / loop/_facade → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- skill_exporter / novel_experience_bridge / online_sample / nli_engine / harness_factors / harness_recursion  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
