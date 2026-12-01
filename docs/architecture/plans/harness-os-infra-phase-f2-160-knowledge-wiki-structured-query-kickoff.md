---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_160_KNOWLEDGE_WIKI_STRUCTURED_QUERY_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-160——knowledge 漏网产品面：wiki_structured_query → apps/evaluation
scope_in: 单文件迁出；harness shim；caller/tests → canonical
scope_out: 不整包迁 knowledge；不宣称 Q3；不拆 wiki_engine
owner: 朱向群
version: 1.0
---

# Phase F2-160 启动纪要 — wiki_structured_query → apps/evaluation

> F2-156 收口后盘点：本模块不在 F2-105 原表/留核表，属漏网产品面。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `wiki_structured_query` → `apps/evaluation/wiki_structured_query` |
| 理由 | Wiki 结构化查询产品面 |
| 兼容 | harness/knowledge 薄 shim |

## 2. 非本切片

- knowledge_writeback（F2-161）
- wiki_engine / 检索栈留核

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
