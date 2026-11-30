---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_7_GENERATION_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: F2-7——harness/generation 迁出至 apps/document_intelligence
scope_in: answer_generator → document_intelligence；harness shim；materials_chat canonical
scope_out: 不宣称 Q3 达标；不迁 document/ 整包；不改 RAG 语义
owner: 朱向群
version: 1.0
---

# Phase F2-7 启动纪要 — generation → document_intelligence

> 规划：Phase F2。前置：F2-1..6。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `harness/generation/answer_generator.py` → `core/apps/document_intelligence/` |
| 理由 | RAG 答生属文档智能应用面；与 `answer_strategy` 同树 |
| 兼容 | `harness/generation` 薄 re-export shim |
| 生产 | `materials_chat` → canonical |

**验收**：shim + canonical import；py_compile / 导入绿。

## 2. 非本切片

- `document/` / `deployment/` 整包迁出  
- 答生策略与 chunking 重构  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
