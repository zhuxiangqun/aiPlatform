---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_76_KPIPE_RETRIEVER_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-76——knowledge_pipeline 子模块：retriever → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/tests/crag canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 fact_ledger；不宣称 N24
owner: 朱向群
version: 1.0
---

# Phase F2-76 启动纪要 — retriever → apps/evaluation

> 规划：F2-75 已迁 resolver；本切片迁 GraphRAGRetriever。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `retriever` → `apps/evaluation` |
| 理由 | GraphRAG 检索属知识评测产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim（fact_ledger/crag 经 shim 或 canonical） |
| 生产 | facade / retrieval_crag → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger（厚核心 keep-observe；不本批整文件迁出）

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
