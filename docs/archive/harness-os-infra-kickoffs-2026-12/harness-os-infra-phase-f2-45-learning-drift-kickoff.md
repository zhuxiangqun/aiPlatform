---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_45_LEARNING_DRIFT_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-45——learning 厚包子模块：tool_drift/partner/proposal → apps/learning
scope_in: 三文件迁出；harness shim；tool syscall/loop/wiki_proposals/evo canonical
scope_out: 不宣称 Q3 达标；不整包迁 harness/learning
owner: 朱向群
version: 1.0
---

# Phase F2-45 启动纪要 — learning drift/partner/proposal → apps/learning

> 规划：F2-44 已迁 feedback/kpi；本切片迁工具漂移与伙伴/提案簇。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `tool_drift_detector` + `partner_selector` + `proposal_store` → `apps/learning` |
| 理由 | 工具漂移检测、伙伴选择与提案库属 Learning 产品面 |
| 兼容 | harness 对应薄 shim |
| 生产 | syscalls/tool / loop / wiki_proposals / evo_compute → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- agent_network / agent_specialization / cmm_graduation  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
