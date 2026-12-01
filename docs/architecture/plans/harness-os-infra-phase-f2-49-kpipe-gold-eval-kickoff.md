---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_49_KPIPE_GOLD_EVAL_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-49——knowledge_pipeline 子模块：knowledge_gold_eval → apps/evaluation
scope_in: 单文件迁出；harness shim；facade/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不宣称 Q3 达标
owner: 朱向群
version: 1.0
---

# Phase F2-49 启动纪要 — knowledge_gold_eval → apps/evaluation

> 规划：产品厚包（eval/learning/training）已结；本切片启动 knowledge_pipeline 评测面子模块迁出。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `knowledge_gold_eval` → `apps/evaluation` |
| 理由 | 知识域黄金集评测 / LLM judge 产品门属 Eval 产品面 |
| 兼容 | harness/knowledge_pipeline 薄 shim |
| 依赖 | 仍可读 `fact_ledger`（内核事实账本，留 knowledge_pipeline） |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- confidence_calibration / conformance_pack / lv4_* / slo_telemetry / fact_ledger 等  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
