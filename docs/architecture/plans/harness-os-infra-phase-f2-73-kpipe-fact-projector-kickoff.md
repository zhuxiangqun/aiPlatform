---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_73_KPIPE_FACT_PROJECTOR_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-73——knowledge_pipeline 子模块：fact_projector → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 fact_ledger；不宣称 N24
owner: 朱向群
version: 1.0
---

# Phase F2-73 启动纪要 — fact_projector → apps/evaluation

> 规划：F2-72 已迁 link_traverse；本切片迁 Fact→Graph 投影读模型。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `fact_projector` → `apps/evaluation` |
| 理由 | Fact→Graph 投影/重建分类属知识评测产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim |
| 生产 | facade → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger / extractor / resolver / retriever 等厚核心

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
