---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_75_KPIPE_RESOLVER_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-75——knowledge_pipeline 子模块：resolver → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 fact_ledger；不宣称 N24
owner: 朱向群
version: 1.0
---

# Phase F2-75 启动纪要 — resolver → apps/evaluation

> 规划：F2-74 已迁 extractor；本切片迁 CrossDomainResolver。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `resolver` → `apps/evaluation` |
| 理由 | 跨域实体解析属知识评测产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim（fact_ledger 经 shim） |
| 生产 | facade → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger / retriever（后续切片）

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
