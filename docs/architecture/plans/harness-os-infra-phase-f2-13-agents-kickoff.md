---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_13_AGENTS_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-13——harness/agents 剩余 KPI/Strategy 迁出至 core/apps/agents
scope_in: kpi_agent / strategy_agent → apps/agents；harness shim；value roles + evo_compute caller 改 canonical
scope_out: 不宣称 Q3 达标；不迁 tools/toolsets；不改半自动 Agent 语义
owner: 朱向群
version: 1.0
---

# Phase F2-13 启动纪要 — agents KPI/Strategy → apps/agents

> 规划：Phase F2。前置：F2-1..12；apps/agents 已有对话/RAG 等实现。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `harness/agents/{kpi,strategy}_agent.py` → `core/apps/agents/` |
| 理由 | 半自动业务助手属应用面；F1 `relocate-apps` |
| 兼容 | `harness/agents` 薄 re-export shim |
| 生产 | value roles / evo_compute / 单测 → canonical |

**验收**：shim + canonical import；`test_semi_auto_agents` 绿。

## 2. 非本切片

- `tools/toolsets`（syscall 治理，另立）  
- Agent 运行时语义变更  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
