---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_61_KPIPE_DEPLOYED_RBAC_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-61——knowledge_pipeline 子模块：deployed_rbac_policy → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不宣称 N18 certified
owner: 朱向群
version: 1.0
---

# Phase F2-61 启动纪要 — deployed_rbac_policy → apps/evaluation

> 规划：F2-60 已迁 constraint_layers；本切片迁部署侧 RBAC 真源门禁（N18）。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `deployed_rbac_policy` → `apps/evaluation` |
| 理由 | 部署 RBAC suite/gate 属 Eval 产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim |
| 生产 | facade → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger / extractor / resolver / retriever / source_policy / wiki_rebuild 等  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
