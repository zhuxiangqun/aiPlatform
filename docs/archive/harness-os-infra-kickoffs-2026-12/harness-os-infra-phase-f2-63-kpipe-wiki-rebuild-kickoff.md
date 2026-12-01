---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_63_KPIPE_WIKI_REBUILD_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-63——knowledge_pipeline 子模块：wiki_rebuild → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 fact_ledger/fact_projector；不宣称 N05 certified
owner: 朱向群
version: 1.0
---

# Phase F2-63 启动纪要 — wiki_rebuild → apps/evaluation

> 规划：F2-62 已迁 source_policy；本切片迁 Wiki 有条件重建（N05 residual/产品面）。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `wiki_rebuild` → `apps/evaluation` |
| 理由 | Wiki 重建 suite/gate/产品面属 Eval 产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim |
| 生产 | facade → canonical；仍依赖 fact_ledger / fact_projector / wiki_fts |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger / fact_projector / extractor / resolver / retriever / knowledge_migration 等  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
