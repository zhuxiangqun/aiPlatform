---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_30_RAG_DIAGNOSTICS_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-30——evaluation 厚包子模块：rag_diagnostics_collector → apps/evaluation
scope_in: rag_diagnostics_collector 迁出；harness shim；diagnostics/cron canonical；registry/CAPABILITIES 路径
scope_out: 不宣称 Q3 达标；不整包迁 harness/evaluation；不改诊断语义
owner: 朱向群
version: 1.0
---

# Phase F2-30 启动纪要 — rag_diagnostics_collector → apps/evaluation

> 规划：F2-22 厚包「按子模块立项」；F2-23..29 已迁 runner…self_review。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `rag_diagnostics_collector.py` → `core/apps/evaluation/` |
| 理由 | RAG 质量诊断仪表盘属 Eval 产品面；与 rag_evaluator 同包 |
| 兼容 | `harness/evaluation/rag_diagnostics_collector` 薄 shim |
| 生产 | diagnostics routers / cron → canonical |

**验收**：`from core.apps.evaluation.rag_diagnostics_collector import RAGDiagnosticsCollector`；shim 兼容。

## 2. 非本切片

- policy / system_health / 其余评测辅助模块整包迁出  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
