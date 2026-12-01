---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_156_KNOWLEDGE_PRODUCT_WAVE_CLOSE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-156——knowledge 产品面迁出波收口（scout 表可迁项已完成；余核 keep-observe）
scope_in: 标注 F2-105..155 收口；更新 F1 allowlist/BOUNDARY；列留核清单
scope_out: 不整包迁 knowledge；不宣称 Q3/relocate-done；不拆 wiki_engine/domain_router
owner: 朱向群
version: 1.0
---

# Phase F2-156 启动纪要 — knowledge 产品面波收口

> 规划：F2-105 scout 可迁产品面已于 F2-106..155 逐项迁出。本切片**仅收口**，无新物理迁出。

## 1. 本切片决议

| 项 | 决议 |
|----|------|
| 目标 | 宣布 knowledge **产品面波收口**（非包级 relocate-done） |
| 包级 | 仍 **keep-observe（partial）** |
| 物理迁出 | **无** |
| 覆盖 | F2-106..155 已迁至 `apps/evaluation` / `apps/document` / `apps/learning`（harness shim） |

**验收**：本文件落盘；F1 yaml/md + BOUNDARY 标注 F2-156；无代码物理迁出。

## 2. 留核机制（继续 keep-observe）

| 模块簇 | 代表 | 理由 |
|--------|------|------|
| 域路由 / 上下文 | `domain_router`、`context_bus`、`adaptive_context`、`ontology_bus` | 运行时注入与域分类 SSOT |
| Wiki 权威引擎 | `wiki_engine`、`wiki_read_model`、`wiki_fts`、`_bg_tasks` | 持久知识库核 |
| 检索栈 | `retriever` / hybrid / embedder / reranker / orchestrated_* 等 | RAG/syscall 基础设施 |
| 本体核 | `knowledge_ontology`、`ontology_loader`、`versioned_ontology_store` 等 | T-Box/A-Box/写门 |
| 图/能力核 | `code_graph`、`capability_graph`、`cap_graph_persist` 等 | 运行时图与同步 |
| 知识创造机制 | `seci_engine`、`convergence_engine` | SECI 总线机制 |
| 横切契约 | `callbacks`、`process_orchestrator`、`sla_monitor`、`symbol_health` 等 | Loop/调度/契约 |

## 3. 非本切片

- 整包 `knowledge/` relocate-done / 满季 F5  
- `wiki_engine` / `domain_router` 拆分另立项  

## 4. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
