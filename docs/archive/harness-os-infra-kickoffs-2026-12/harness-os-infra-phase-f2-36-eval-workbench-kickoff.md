---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_36_EVAL_WORKBENCH_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-36——evaluation 厚包子模块：workbench/auto/compare/release_scorecard → apps/evaluation
scope_in: 四文件迁出；harness shim；integration/pipeline_eval/tests canonical
scope_out: 不宣称 Q3 达标；不整包迁 harness/evaluation
owner: 朱向群
version: 1.0
---

# Phase F2-36 启动纪要 — eval workbench cluster → apps/evaluation

> 规划：F2-35 已迁 policy/dimensions；本切片迁依赖 dimensions 的 workbench 簇。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `workbench.py` + `auto.py` + `compare.py` + `release_scorecard.py` → `core/apps/evaluation/` |
| 理由 | 评测工作台/自动评测/对比/发布记分卡属 Eval 产品面；与 dimensions 同包 |
| 兼容 | harness 对应薄 shim |
| 生产 | CoreFacade / integration / pipeline_eval → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- evidence_diff / standards_validator / 其余辅助模块  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
