---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_53_KPIPE_SLO_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-53——knowledge_pipeline 子模块：slo_telemetry → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/ops_console/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 fact_ledger/extractor；不宣称 SLO certified/attainment 生产达标
owner: 朱向群
version: 1.0
---

# Phase F2-53 启动纪要 — slo_telemetry → apps/evaluation

> 规划：F2-52 已迁 lv4_*；本切片迁知识 SLO 遥测与告警候选评测面。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `slo_telemetry` → `apps/evaluation` |
| 理由 | SLO 接线/达标窗口/告警候选属 Eval 产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim |
| 生产 | facade / ops_console → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- fact_ledger / extractor / resolver / retriever / ops_console 等  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
