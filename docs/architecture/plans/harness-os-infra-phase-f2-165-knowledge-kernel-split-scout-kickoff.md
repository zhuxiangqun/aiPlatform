---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_165_KNOWLEDGE_KERNEL_SPLIT_SCOUT_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-165——knowledge 余核拆分 scout：区分真核 vs 可剥外围；本切片不物理迁出
scope_in: 分类真核/外围可剥；更新 F1/BOUNDARY；拟定 F2-166+ 首刀
scope_out: 不迁 wiki_engine/domain_router/检索栈/本体核/图核/SECI；不宣称包级 relocate-done
owner: 朱向群
version: 1.0
---

# Phase F2-165 启动纪要 — knowledge 余核拆分 scout

> 前置：F2-105..164 产品面已收口。本切片按「拆核」开外围剥离波——**仅出候选表**。

## 1. 决议

| 项 | 决议 |
|----|------|
| 目标 | 真核 vs 外围可剥两表 |
| 包级 | 仍 keep-observe（partial） |
| 物理迁出 | **无**（本切片）；F2-166..170 已完成；F2-171 收口 |
| 默认 canonical | `apps/evaluation`（学习相关仍可 `apps/learning`） |

## 2. 真核（本波不迁）

| 簇 | 代表 |
|----|------|
| Wiki 权威 | `wiki_engine`、`wiki_read_model`、`wiki_fts`、`_bg_tasks` |
| 域路由/上下文 | `domain_router`、`context_bus`、`adaptive_context`、`ontology_bus` |
| 检索栈 | `retriever`、`wiki_retriever`、`sqlite_retriever`、`hybrid_retriever`、`embedder`、`reranker`、`hyde_expander`、`query_rewriter`、`orchestrated_retrieval`、`post_retrieval_governor`、`semantic_cache*`、`doc_compressor`、`query_guard`、`utils`、`types`、`db`、`graph` |
| 本体核 | `knowledge_ontology`、`ontology_loader`、`versioned_ontology_store`、`ontology_yaml_gate`、`knowledge_action`、`knowledge_abox_builder`、`ontology_query_mapper`、`ontology_constraint_compiler`、`knowledge_markings`、`sql_ontology` |
| 图/能力核 | `code_graph*`、`capability_graph`、`cap_graph_persist`、`skill_deps`、`cross_domain_bridge`、`graph_sync`、`recon_subgraph` |
| 创造机制 | `seci_engine`、`convergence_engine` |
| 契约 | `callbacks`、`complexity_router`、`text_cleaner` |

## 3. 外围可剥（F2-166+）

| 模块 | 理由 | 序 |
|------|------|----|
| `scene_model` | 场景模板产品面 | **F2-166 已迁** |
| `process_orchestrator` | 跨域流程编排产品面 | **F2-167 已迁** |
| `sla_monitor` | SLA 监控运维面 | **F2-168 已迁** |
| `provenance` | 声明级溯源产品面 | **F2-169 已迁** |
| `symbol_health` | 符号健康/诊断面 | **F2-170 已迁** |

## 4. 非本切片

- wiki_engine 文件内拆分另立（高风险）
- 满季 F5 / 其它厚包余核

## 5. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
