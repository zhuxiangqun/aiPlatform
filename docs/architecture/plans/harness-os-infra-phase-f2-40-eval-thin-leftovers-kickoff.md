---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_40_EVAL_THIN_LEFTOVERS_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-40——evaluation 残留薄模块：skill/nli/factors/recursion/online/novel → apps/evaluation
scope_in: 六文件迁出；harness shim；agents/memory/meta/execution/eval callers canonical
scope_out: 不宣称 Q3 达标；不整包删除 harness/evaluation
owner: 朱向群
version: 1.0
---

# Phase F2-40 启动纪要 — eval thin leftovers → apps/evaluation

> 规划：F2-39 已迁 robustness/drift 簇；本切片清 evaluation 残留薄模块。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `skill_exporter` + `novel_experience_bridge` + `online_sample` + `nli_engine` + `harness_factors` + `harness_recursion` → `apps/evaluation` |
| 理由 | 导出、NLI、在线采样、harness 因子/递归库属 Eval/治理产品面 |
| 兼容 | harness 对应薄 shim |
| 生产 | agents / memory / org_harness_metrics / loop / stage_reflection / code_review_gold / hallucination_tracker → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- 不删除 `harness/evaluation` 包；standards_rules.yaml 等非 py 残留另议  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
