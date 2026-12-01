---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_43_LEARNING_EXPERIENCE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-43——learning 厚包子模块：experience/refine 簇 → apps/learning
scope_in: 五文件迁出；harness shim；pipeline/loop/evo/cron/hooks canonical
scope_out: 不宣称 Q3 达标；不整包迁 harness/learning
owner: 朱向群
version: 1.0
---

# Phase F2-43 启动纪要 — learning experience/refine cluster → apps/learning

> 规划：F2-42 已迁 skill 簇；本切片迁经验向量与 Agent 精炼簇。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `experience_vector` + `success_generalizer` + `learn_nudge_hook` + `agent_refiner` + `apply_mature_refinements` → `apps/learning` |
| 理由 | 经验缓存、成功泛化、学习轻推与 Agent 精炼属 Learning 产品面 |
| 兼容 | harness 对应薄 shim |
| 生产 | pipeline_engine / loop / evo_compute / cron / hooks / approval → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- feedback_radar / tool_drift_detector / partner_selector / proposal_store / kpi_tracker / agent_network 等  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
