---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_18_DATA_SOURCE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-18——harness/data_source（realtime_context）迁出至 core/apps/agents
scope_in: realtime_context → apps/agents；harness shim；materials_chat 改 canonical
scope_out: 不宣称 Q3 达标；不迁 ontology_engine.data_source；不改 RunContext 映射语义
owner: 朱向群
version: 1.0
---

# Phase F2-18 启动纪要 — data_source/realtime_context → apps/agents

> 规划：Phase F2 keep-observe 续。前置：F2-17 models→workbench。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `harness/data_source/realtime_context.py` → `core/apps/agents/` |
| 理由 | 本文件自 `materials_chat` 拆出；属 Agents 应用面桥接，非机制内核；F1 `keep-observe`→relocate |
| 兼容 | `harness/data_source` 薄 re-export shim |
| 生产 | `materials_chat` → canonical |
| 澄清 | SQL/API/File 多后端仍在 `ontology_engine.data_source`（未迁） |

**验收**：shim + canonical import；`fetch_realtime_context` 经 `core.apps.agents.realtime_context`。

## 2. 非本切片

- `ontology_engine/data_source.py`  
- `actions/` / `artifacts/` / `practice/`  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
