---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_114_KNOWLEDGE_REPARSE_QUEUE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-114——knowledge 子模块：reparse_queue → apps/document
scope_in: 单文件迁出；harness shim；caller/tests → canonical
scope_out: 不整包迁 knowledge；不宣称 Q3
owner: 朱向群
version: 1.0
---

# Phase F2-114 启动纪要 — reparse_queue → apps/document

> 规划：F2-113 之后；本切片迁 HITL 文档重解析队列（scout 建议 apps/document）。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `reparse_queue` → `apps/document/reparse_queue` |
| 理由 | HITL 文档重解析队列；与 document 解析/OCR 产品面同仓 |
| 兼容 | harness/knowledge 薄 shim |

**验收**：canonical import；shim 兼容；路径敏感单测指向 apps。

## 2. 非本切片

- 能力图健康 / active_synthesis 等  
- wiki_engine / domain_router 留核  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
