---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_113_KNOWLEDGE_DOC_QUALITY_MONITOR_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-113——knowledge 子模块：doc_quality_monitor → apps/document
scope_in: 单文件迁出；harness shim；caller/tests → canonical
scope_out: 不整包迁 knowledge；不宣称 Q3
owner: 朱向群
version: 1.0
---

# Phase F2-113 启动纪要 — doc_quality_monitor → apps/document

> 规划：F2-112 之后；本切片迁 文档解析质量退化监控（行业基线/漂移）（scout 建议 apps/document）。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `doc_quality_monitor` → `apps/document/doc_quality_monitor` |
| 理由 | 文档解析质量退化监控（行业基线/漂移）；与 document 解析/OCR 产品面同仓 |
| 兼容 | harness/knowledge 薄 shim |

**验收**：canonical import；shim 兼容；路径敏感单测指向 apps。

## 2. 非本切片

- reparse_queue（F2-114）等  
- wiki_engine / domain_router 留核  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
