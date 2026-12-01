---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_65_KPIPE_IMPLEMENTER_SEMANTICS_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-65——knowledge_pipeline 子模块：implementer_semantics → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 fact_ledger / extractor / resolver / retriever；不宣称 N18 certified
owner: 朱向群
version: 1.0
---

# Phase F2-65 启动纪要 — implementer_semantics → apps/evaluation

> 规划：F2-64 已迁 knowledge_migration；本切片迁 N18 实现方语义 suite/gate。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `implementer_semantics` → `apps/evaluation` |
| 理由 | N18 实现方语义探针套件 + 门槛门属 Eval 产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim |
| 生产 | facade → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger / extractor / resolver / retriever / object_set / ontology_package / record_semantics 等

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
