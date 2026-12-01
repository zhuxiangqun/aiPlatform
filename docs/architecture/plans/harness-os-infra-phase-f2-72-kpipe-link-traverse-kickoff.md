---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_72_KPIPE_LINK_TRAVERSE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-72——knowledge_pipeline 子模块：link_traverse → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 fact_ledger；不宣称 N24
owner: 朱向群
version: 1.0
---

# Phase F2-72 启动纪要 — link_traverse → apps/evaluation

> 规划：F2-71 已迁 sdk_generator；本切片迁 link.traverse BFS 只读遍历。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `link_traverse` → `apps/evaluation` |
| 理由 | W6 link.traverse 只读图遍历属知识评测产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim |
| 生产 | facade → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger / extractor / resolver / retriever / fact_projector 等

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
