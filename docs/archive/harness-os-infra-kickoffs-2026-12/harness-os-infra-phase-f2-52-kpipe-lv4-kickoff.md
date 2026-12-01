---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_52_KPIPE_LV4_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-52——knowledge_pipeline 子模块：lv4_* → apps/evaluation
scope_in: lv4_false_positive_gate + lv4_bounded_auto_close 迁出；harness shim；facade/registry/tests canonical
scope_out: 不整包迁 knowledge_pipeline；不迁 slo_telemetry/fact_ledger/extractor；不宣称 N08 certified
owner: 朱向群
version: 1.0
---

# Phase F2-52 启动纪要 — lv4_* → apps/evaluation

> 规划：F2-51 已迁 conformance_pack；本切片迁 Lv4 误报门与有界 auto-close 评估面。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `lv4_false_positive_gate` + `lv4_bounded_auto_close` → `apps/evaluation` |
| 理由 | N08 评测/门禁套件属 Eval 产品面；二者紧耦合一并迁 |
| 兼容 | harness/knowledge_pipeline 薄 shim |
| 生产 | facade / action_registry → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- slo_telemetry / fact_ledger / extractor / resolver / retriever 等  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
