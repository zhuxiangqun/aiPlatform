---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_67_KPIPE_OBJECT_SET_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-67——knowledge_pipeline 子模块：object_set → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 fact_ledger / object_type_publish；不宣称 N07/N22 certified
owner: 朱向群
version: 1.0
---

# Phase F2-67 启动纪要 — object_set → apps/evaluation

> 规划：F2-66 已迁 record_semantics；本切片迁 ObjectSet 查询 + filter/where 产品 suite/gate。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `object_set` → `apps/evaluation` |
| 理由 | ObjectSet 查询与 N07/N22 filter/where 产品 suite/gate 属 Eval/知识查询产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim（fact_ledger/sdk_generator 经 shim） |
| 生产 | facade → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger / extractor / resolver / retriever / object_type_publish / ontology_package / scenario_branch / sdk_generator 等

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
