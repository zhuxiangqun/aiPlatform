---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_10_DOCUMENT_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-10——harness/document 迁出至 core/apps/document（文档解析/转写面）
scope_in: protocol/converters/parsers/chunker/video/transcriber/ocr/template_engine → apps/document；harness shim；生产 caller 改 canonical
scope_out: 不宣称 Q3 达标；不并入 document_intelligence；不改解析语义；不迁 multimodal/agents/tools
owner: 朱向群
version: 1.0
---

# Phase F2-10 启动纪要 — document → apps/document

> 规划：Phase F2。前置：F2-1..9。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `harness/document` → `core/apps/document` |
| 理由 | 格式解析/OCR/转写属文档应用面，非机制内核；F1 `relocate-apps` |
| 兼容 | `harness/document` 薄 re-export shim（含 converters 子模块） |
| 生产 | CoreFacade / kb_facade / ontology / tools / document_intelligence → canonical |
| 边界 | 与 `document_intelligence`（RAG 策略）分树；本包只管 ingest/convert |

**验收**：shim + canonical import；`test_document_protocol` / wiring 绿；py_compile 绿。

## 2. 非本切片

- `multimodal/` / `agents/` / `tools/` / `digital_human/` 迁出  
- MinerU / Whisper 语义变更  
- 管理端文档 UI  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
