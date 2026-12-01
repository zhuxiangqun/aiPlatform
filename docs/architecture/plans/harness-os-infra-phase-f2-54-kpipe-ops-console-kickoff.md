---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_54_KPIPE_OPS_CONSOLE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-54——knowledge_pipeline 子模块：ops_console → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 fact_ledger/extractor/unified_audit；不宣称 N24 certified
owner: 朱向群
version: 1.0
---

# Phase F2-54 启动纪要 — ops_console → apps/evaluation

> 规划：F2-53 已迁 slo_telemetry；本切片迁知识运维台（N24 residual/产品面）。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `ops_console` → `apps/evaluation` |
| 理由 | 运维台 snapshot/suite/gate/导出属 Eval 产品面；依赖已迁 slo_telemetry |
| 兼容 | harness/knowledge_pipeline 薄 shim |
| 生产 | facade → canonical；仍懒加载 unified_audit_bus / object_type_publish |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger / extractor / resolver / retriever / unified_audit_* / object_type_publish 等  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
