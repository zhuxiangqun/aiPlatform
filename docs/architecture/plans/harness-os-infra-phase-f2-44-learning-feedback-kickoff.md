---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_44_LEARNING_FEEDBACK_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-44——learning 厚包子模块：feedback/kpi/operation → apps/learning
scope_in: 三文件迁出；harness shim；cron/syscalls/evo/rag_diagnostics canonical
scope_out: 不宣称 Q3 达标；不整包迁 harness/learning
owner: 朱向群
version: 1.0
---

# Phase F2-44 启动纪要 — learning feedback/kpi cluster → apps/learning

> 规划：F2-43 已迁 experience/refine；本切片迁反馈雷达与 KPI/操作录制簇。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `feedback_radar` + `kpi_tracker` + `operation_recorder` → `apps/learning` |
| 理由 | 规格反馈、KPI 聚合与操作录制属 Learning 产品面 |
| 兼容 | harness 对应薄 shim |
| 生产 | cron / skill+tool syscalls / evo_compute / rag_diagnostics_collector → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- tool_drift_detector / partner_selector / proposal_store / agent_network / agent_specialization / cmm_graduation  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
