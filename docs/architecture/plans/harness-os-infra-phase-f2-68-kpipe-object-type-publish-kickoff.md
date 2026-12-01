---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_68_KPIPE_OBJECT_TYPE_PUBLISH_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-68——knowledge_pipeline 子模块：object_type_publish → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/tests/ops_console canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 fact_ledger；不宣称 N02 certified
owner: 朱向群
version: 1.0
---

# Phase F2-68 启动纪要 — object_type_publish → apps/evaluation

> 规划：F2-67 已迁 object_set；本切片迁 ObjectType 人审发布 + bulk/seed 产品 suite/gate。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `object_type_publish` → `apps/evaluation` |
| 理由 | N02 ObjectType 发布门户与 bulk/seed 产品 suite/gate 属 Eval 产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim（ontology_package 经 shim） |
| 生产 | facade / ops_console → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger / extractor / resolver / retriever / ontology_package / scenario_branch / sdk_generator / fact_projector / link_traverse 等

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
