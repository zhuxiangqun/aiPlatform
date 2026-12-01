---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_92_ONTOLOGY_GAP_DETECTOR_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-92——ontology_engine 子模块：knowledge_gap_detector → apps/evaluation
scope_in: 单文件迁出；harness shim；caller/tests → canonical
scope_out: 不整包迁 ontology_engine；不迁 sirg/audit_rules；不宣称 Q3
owner: 朱向群
version: 1.0
---

# Phase F2-92 启动纪要 — knowledge_gap_detector → apps/evaluation

> 规划：F2-91 scout 已立候选表；本切片迁首刀产品/评测面缺口检测。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `knowledge_gap_detector` → `apps/evaluation/knowledge_gap_detector` |
| 理由 | 查询缺口检测属知识评测/运维产品面；maturity/wiki/diagnostics 消费 |
| 兼容 | harness/ontology_engine 薄 shim |
| 依赖 | 仍可读 `GraphIndex` / `ontology_query_mapper`（留 harness） |

**验收**：canonical import；shim 兼容；路径敏感单测指向 apps；相关调用可绿。

## 2. 非本切片

- sirg_auditor / audit_rules / knowledge_synthesis / mapper 簇等  
- engine / graph_index / action_registry 留核  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
