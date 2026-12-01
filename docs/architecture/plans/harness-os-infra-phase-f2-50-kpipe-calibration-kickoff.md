---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_50_KPIPE_CALIBRATION_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-50——knowledge_pipeline 子模块：confidence_calibration → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/fact_ledger/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不宣称 Q3 达标
owner: 朱向群
version: 1.0
---

# Phase F2-50 启动纪要 — confidence_calibration → apps/evaluation

> 规划：F2-49 已迁 knowledge_gold_eval；本切片迁置信度校准流水线。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `confidence_calibration` → `apps/evaluation` |
| 理由 | 校准报告/ECE/门禁属 Eval 产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim |
| 生产 | facade / fact_ledger → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- conformance_pack / lv4_* / slo_telemetry / fact_ledger 等  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
