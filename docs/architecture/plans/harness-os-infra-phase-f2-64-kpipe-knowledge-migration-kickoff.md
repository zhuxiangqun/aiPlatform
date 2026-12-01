---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_64_KPIPE_KNOWLEDGE_MIGRATION_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-64——knowledge_pipeline 子模块：knowledge_migration → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 fact_ledger；不宣称 N11/N14 certified/生产切写
owner: 朱向群
version: 1.0
---

# Phase F2-64 启动纪要 — knowledge_migration → apps/evaluation

> 规划：F2-63 已迁 wiki_rebuild；本切片迁 Knowledge Migration 双写/对账/切写门禁。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `knowledge_migration` → `apps/evaluation` |
| 理由 | 迁移作业 suite/gate/生产就绪回执属 Eval 产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim |
| 生产 | facade → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger / extractor / resolver / retriever / object_set / ontology_package 等  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
