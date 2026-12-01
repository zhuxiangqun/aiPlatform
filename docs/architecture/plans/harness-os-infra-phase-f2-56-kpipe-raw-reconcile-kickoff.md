---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_56_KPIPE_RAW_RECONCILE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-56——knowledge_pipeline 子模块：raw_fact_index_reconcile → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 fact_ledger；不宣称 N14 certified/生产切写
owner: 朱向群
version: 1.0
---

# Phase F2-56 启动纪要 — raw_fact_index_reconcile → apps/evaluation

> 规划：F2-55 已迁 query_abstain_citations；本切片迁 Raw↔Fact↔Index 对账门禁（N14）。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `raw_fact_index_reconcile` → `apps/evaluation` |
| 理由 | 对账 suite/gate 属 Eval 产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim |
| 生产 | facade → canonical；仍懒加载 fact_ledger |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger / extractor / resolver / retriever / unified_audit_* / fact_query_audit 等  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
