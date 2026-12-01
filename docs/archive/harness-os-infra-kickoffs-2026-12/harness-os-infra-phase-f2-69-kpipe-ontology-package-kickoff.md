---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_69_KPIPE_ONTOLOGY_PACKAGE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-69——knowledge_pipeline 子模块：ontology_package → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 fact_ledger；不宣称 N24
owner: 朱向群
version: 1.0
---

# Phase F2-69 启动纪要 — ontology_package → apps/evaluation

> 规划：F2-68 已迁 object_type_publish；本切片迁 Ontology Package 版本化语义包。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `ontology_package` → `apps/evaluation` |
| 理由 | W9 Ontology Package 发布/校验/兼容/回滚属知识评测产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim |
| 生产 | facade → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger / extractor / resolver / retriever / scenario_branch / sdk_generator / fact_projector / link_traverse 等

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
