---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_58_KPIPE_UNIFIED_AUDIT_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-58——knowledge_pipeline 子模块：unified_audit_bus/view → apps/evaluation
scope_in: 双文件迁出；harness shim；facade/callers/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 fact_ledger/ontology_package；不宣称 N24 certified
owner: 朱向群
version: 1.0
---

# Phase F2-58 启动纪要 — unified_audit_* → apps/evaluation

> 规划：F2-57 已迁 fact_query_audit；本切片迁 N24 统一审计总线与只读汇合视图。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `unified_audit_bus` + `unified_audit_view` → `apps/evaluation` |
| 理由 | 审计 suite/gate/运维台数据源属 Eval 产品面；二者紧耦合一并迁 |
| 兼容 | harness/knowledge_pipeline 薄 shim |
| 生产 | facade / ops_console / fact_query_audit / fact_ledger → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger / extractor / resolver / retriever / ontology_package / fact_state_machine 等  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
