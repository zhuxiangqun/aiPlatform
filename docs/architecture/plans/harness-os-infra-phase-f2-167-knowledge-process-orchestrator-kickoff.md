---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_167_KNOWLEDGE_PROCESS_ORCHESTRATOR_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-167——knowledge 余核外围：process_orchestrator → apps/evaluation
scope_in: 单文件迁出；harness shim；caller/tests → canonical
scope_out: 不迁 wiki_engine/domain_router/检索栈；不宣称 Q3
owner: 朱向群
version: 1.0
---

# Phase F2-167 启动纪要 — process_orchestrator → apps/evaluation

> F2-165 scout 外围可剥表；本切片迁 跨域流程编排。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `process_orchestrator` → `apps/evaluation/process_orchestrator` |
| 理由 | 跨域流程编排 |
| 兼容 | harness/knowledge 薄 shim |

## 2. 非本切片

- sla_monitor（F2-168）
- 真核留 harness

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
