---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_106_KNOWLEDGE_DOMAIN_MATURITY_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-106——knowledge 子模块：domain_maturity → apps/evaluation
scope_in: 单文件迁出；harness shim；caller/tests → canonical
scope_out: 不整包迁 knowledge；不迁 ontology_completeness/wiki_health；不宣称 Q3
owner: 朱向群
version: 1.0
---

# Phase F2-106 启动纪要 — domain_maturity → apps/evaluation

> 规划：F2-105 scout 已立候选表；本切片迁首刀域成熟度聚合（评测/产品面）。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `domain_maturity` → `apps/evaluation/domain_maturity` |
| 理由 | 6 维域成熟度 + 跨域对比 + 缺口成本属评测/运维产品面 |
| 兼容 | harness/knowledge 薄 shim |
| 依赖 | 仍可读 `DomainRouter` / `GraphIndex` / state_history（留 harness） |

**验收**：canonical import；shim 兼容；路径敏感单测指向 apps。

## 2. 非本切片

- ontology_completeness / ontology_audit / wiki_health_rules 等  
- wiki_engine / domain_router / 检索栈留核  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
