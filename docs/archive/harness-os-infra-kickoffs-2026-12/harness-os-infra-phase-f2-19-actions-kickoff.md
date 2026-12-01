---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_19_ACTIONS_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-19——harness/actions（action_bridge）迁出至 core/apps/agents
scope_in: action_bridge → apps/agents；harness shim；agents router / integration caller 改 canonical
scope_out: 不宣称 Q3 达标；不迁 Fact Ledger revision_action_bridge；不改 webhook 语义
owner: 朱向群
version: 1.0
---

# Phase F2-19 启动纪要 — actions/action_bridge → apps/agents

> 规划：Phase F2 keep-observe 续。前置：F2-18 data_source→agents。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `harness/actions/action_bridge.py` → `core/apps/agents/` |
| 理由 | OperatorAgent 决策→webhook 属 Agents 应用闭环；非机制内核；F1 `keep-observe`→relocate |
| 兼容 | `harness/actions` 薄 re-export shim |
| 生产 | `api/routers/agents` / `integration.agent` → canonical |
| 澄清 | Fact Ledger `revision_action_bridge` 另属 knowledge_pipeline（未迁） |

**验收**：shim + canonical import；`execute_decision_actions` 经 `core.apps.agents.action_bridge`。

## 2. 非本切片

- `practice/` / `artifacts/` / `decision_shadow/`  
- Action Registry / ontology Action Type YAML 改造  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
