---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_37_EVAL_GATES_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-37——evaluation 厚包子模块：evidence/tag/coverage/standards/postprocess → apps/evaluation
scope_in: 五文件迁出；harness shim；integration/pipeline/tests canonical
scope_out: 不宣称 Q3 达标；不整包迁 harness/evaluation
owner: 朱向群
version: 1.0
---

# Phase F2-37 启动纪要 — eval gates cluster → apps/evaluation

> 规划：F2-36 已迁 workbench 簇；本切片迁证据/门禁/标准校验簇。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `evidence_diff` + `tag_assertions` + `coverage_gate` + `standards_validator` + `postprocess` → `apps/evaluation` |
| 理由 | 评测门禁与标准校验属 Eval 产品面 |
| 兼容 | harness 对应薄 shim |
| 生产 | integration / pipeline_eval / pipeline_engine → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- constraint_validator / adoption_metrics / business_value 等较厚辅助模块  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
