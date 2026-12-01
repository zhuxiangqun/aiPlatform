---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_57_KPIPE_FACT_QUERY_AUDIT_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-57——knowledge_pipeline 子模块：fact_query_audit → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/hotpath callers/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 fact_ledger/unified_audit_bus；不宣称 N19 certified
owner: 朱向群
version: 1.0
---

# Phase F2-57 启动纪要 — fact_query_audit → apps/evaluation

> 规划：F2-56 已迁 raw_fact_index_reconcile；本切片迁 Fact/Query 统一审计快照（N19）。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `fact_query_audit` → `apps/evaluation` |
| 理由 | 审计快照 suite/gate + 热路径记录属 Eval 产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim |
| 生产 | facade / syscalls / materials_chat / fact_ledger → canonical；仍懒加载 unified_audit_bus |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger / extractor / resolver / retriever / unified_audit_* / fact_state_machine 等  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
