---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_105_KNOWLEDGE_SCOUT_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-105——knowledge/ 产品面子模块迁出波 scout（候选表）；本切片不物理迁出
scope_in: 分类可迁产品面 vs 留核机制；更新 F1 allowlist/BOUNDARY；拟定 F2-106+ 首刀
scope_out: 不整包迁 knowledge；不物理 relocate；不宣称 Q3/relocate-done；不动 wiki_engine/domain_router 等厚核
owner: 朱向群
version: 1.0
---

# Phase F2-105 启动纪要 — knowledge 产品面 scout

> 规划：F2-104 已结 ontology_engine 产品面波。按 F2-22「厚包按子模块立项」，本切片开 **knowledge/** 迁出波——**仅出候选表**（~113 文件，禁止大爆炸）。

## 1. 本切片决议

| 项 | 决议 |
|----|------|
| 目标 | `knowledge/` → **scout-only**：两张表（可迁产品面 / 留核） |
| 包级 | 仍 **keep-observe（partial）**；F2-106..155 子模块已迁；**F2-156 产品面波收口** |
| 物理迁出 | **无**（本切片）；后续 F2-106..163 已完成；F2-164 residual close |
| 默认 canonical | `apps/evaluation`；学习面可评估 `apps/learning`；文档质量可评估 `apps/document` |

**验收**：本文件落盘；F1 yaml/md + BOUNDARY 标注 F2-105；无代码物理迁出。

## 2. 可迁产品面（候选；F2-106+ 逐项）

| 模块簇 | 代表模块 | 理由 | 建议首波序 |
|--------|----------|------|------------|
| 域成熟度 / 完整度 | `domain_maturity`、`ontology_completeness`、`ontology_audit` | 域健康/评测产品面 | **F2-106..108 已迁** |
| Wiki 质量/健康 | `wiki_health_rules`、`wiki_quality_monitor`、`auto_garden`、`staleness_monitor` | Wiki 运维/质量门 | **F2-109..112 已迁** |
| 文档质量 | `doc_quality_monitor`、`reparse_queue` | 解析质量与 HITL 重解析 | **F2-113..114 已迁→apps/document** |
| 能力图健康 | `cap_health_rules`、`capability_health`、`system_diagnostician` | 诊断/健康看板 | **F2-115..117 已迁** |
| 主动合成 / 候选池 | `active_synthesis`、`candidate_pool` | FDE/知识产品生成面 | **F2-118..119 已迁** |
| 治理看板/管线 | `governance_dashboard`、`governance_pipeline`、`scenario_selector` | 治理产品面 | **F2-120..122 已迁** |
| 学习面 | `learning_paths`、`learning_assessment`、`skill_marketplace`、`skill_curator` | 学习教练/技能市场 | **F2-134..137 已迁→apps/learning** |
| 审计/门禁/导出 | `rule_auditor`、`consistency_gate`、`retrieval_quality_gate`、`mapping_validator`、`okf_exporter`、`model_audit`、`model_fingerprint` | 评测/合规/导出工具面 | **F2-123..129 已迁** |
| ROI/增长/成本 | `knowledge_roi`、`knowledge_growth`、`cost_estimator`、`knowledge_quality` | 度量产品面 | **F2-130..133 已迁** |
| 本体编辑辅助 | `yaml_serializer`、`ontology_importer`、`ontology_api`、`role_view`、`term_resolver` | Ontology Editor 产品面 | **F2-138..142 已迁** |
| 漏网收口 | `knowledge_validator`、`ontology_validator`、`ontology_case_learning`、`wiki_structured_query`、`knowledge_writeback`、`system_evolver`、`learning_ontology` | F2-156 后盘点 | **F2-157..163 已迁** |
| 其它产品工具 | `conversation_ingestor`、`docs_sync`、`wiki_indexer`、`path_planner`、`process_monitor`、`metric_engine`、`scoring_engine`、`knowledge_evolution_llm`、`evolution_runner`、`web_result_quality`、`code_entropy_detector`、`repo_map`、`security_view` | 按 caller 密度再排期 | **F2-143..155 已迁** |

## 3. 留核机制（keep-observe；本波不迁）

| 模块簇 | 代表 | 理由 |
|--------|------|------|
| 域路由 / 上下文 | `domain_router`、`context_bus`、`adaptive_context`、`ontology_bus` | 运行时注入与域分类 SSOT |
| Wiki 权威引擎 | `wiki_engine`、`wiki_read_model`、`wiki_fts`、`_bg_tasks` | 持久知识库核 |
| 检索栈 | `retriever`、`wiki_retriever`、`sqlite_retriever`、`hybrid_retriever`、`embedder`、`reranker`、`hyde_expander`、`query_rewriter`、`orchestrated_retrieval`、`post_retrieval_governor`、`semantic_cache*`、`doc_compressor`、`query_guard`、`utils`、`types`、`db`、`graph` | RAG/syscall 基础设施 |
| 本体核 | `knowledge_ontology`、`ontology_loader`、`versioned_ontology_store`、`ontology_yaml_gate`、`knowledge_action`、`knowledge_abox_builder`、`ontology_query_mapper`、`ontology_constraint_compiler`、`knowledge_markings`、`sql_ontology` | T-Box/A-Box/写门 |
| 图/能力核 | `code_graph`、`code_graph_persist`、`capability_graph`、`cap_graph_persist`、`skill_deps`、`cross_domain_bridge`、`graph_sync`、`recon_subgraph` | 运行时图与同步 |
| 知识创造机制 | `seci_engine`、`convergence_engine` | SECI 总线机制 |
| 横切契约 | `callbacks`、`complexity_router`、`process_orchestrator`、`sla_monitor`、`scene_model`、`text_cleaner`、`provenance`、`symbol_health` | Loop/调度/契约 |

## 4. 非本切片 / 后续状态

- ~~F2-106+ 物理 relocate~~ → **F2-106..163 已完成**（含漏网 F2-157..163）；**F2-164 residual close**
- 整包 `knowledge/` relocate-done / 满季 F5（仍另立）
- `wiki_engine` / `domain_router` 拆分另立项

## 5. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
