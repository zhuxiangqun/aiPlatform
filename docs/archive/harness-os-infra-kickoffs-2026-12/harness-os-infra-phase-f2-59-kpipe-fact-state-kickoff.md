---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_59_KPIPE_FACT_STATE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-59——knowledge_pipeline 子模块：fact_state_machine → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/callers/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 fact_ledger/source_policy；不宣称 N12/N03/N04 certified
owner: 朱向群
version: 1.0
---

# Phase F2-59 启动纪要 — fact_state_machine → apps/evaluation

> 规划：F2-58 已迁 unified_audit_*；本切片迁 Fact/Claim 状态机与 reviewer 门禁。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `fact_state_machine` → `apps/evaluation` |
| 理由 | 状态机 suite/gate / reviewer RBAC 门属 Eval 产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim |
| 生产 | facade / fact_ledger / source_policy → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger / extractor / resolver / retriever / source_policy / constraint_layers 等  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
