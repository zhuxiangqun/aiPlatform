---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_51_KPIPE_CONFORMANCE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-51——knowledge_pipeline 子模块：conformance_pack → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不宣称 Q3 达标
owner: 朱向群
version: 1.0
---

# Phase F2-51 启动纪要 — conformance_pack → apps/evaluation

> 规划：F2-50 已迁 confidence_calibration；本切片迁符合性/试点认证包。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `conformance_pack` → `apps/evaluation` |
| 理由 | 符合性目录与试点认证门禁属 Eval 产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- lv4_* / slo_telemetry / fact_ledger / extractor 等  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
