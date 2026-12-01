---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_60_KPIPE_CONSTRAINT_LAYERS_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-60——knowledge_pipeline 子模块：constraint_layers → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/hotpath callers/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 fact_ledger；不宣称 N20 certified
owner: 朱向群
version: 1.0
---

# Phase F2-60 启动纪要 — constraint_layers → apps/evaluation

> 规划：F2-59 已迁 fact_state_machine；本切片迁知识面 L1/L2/L3 约束分层（N20）。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `constraint_layers` → `apps/evaluation` |
| 理由 | 约束分层 suite/gate + 热路径挂栈属 Eval 产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim |
| 生产 | facade / fact_ledger / retrieval / materials_chat / query_abstain → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger / extractor / resolver / retriever / source_policy / deployed_rbac_policy 等  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
