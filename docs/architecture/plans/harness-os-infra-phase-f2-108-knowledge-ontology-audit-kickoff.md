---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_108_KNOWLEDGE_ONTOLOGY_AUDIT_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-108——knowledge 子模块：ontology_audit → apps/evaluation
scope_in: 单文件迁出；harness shim；caller/tests → canonical
scope_out: 不整包迁 knowledge；不宣称 Q3
owner: 朱向群
version: 1.0
---

# Phase F2-108 启动纪要 — ontology_audit → apps/evaluation

> 规划：F2-107 已迁 ontology_completeness；本切片迁本体审计报告（诊断/治理产品面）。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `ontology_audit` → `apps/evaluation/ontology_audit` |
| 理由 | 域健康审计报告供 diagnostics / system_health / ontology editor 消费 |
| 兼容 | harness/knowledge 薄 shim |

**验收**：canonical import；shim 兼容；路径敏感单测指向 apps。

## 2. 非本切片

- wiki_health_rules / wiki_quality_monitor 等  
- wiki_engine / domain_router 留核  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
