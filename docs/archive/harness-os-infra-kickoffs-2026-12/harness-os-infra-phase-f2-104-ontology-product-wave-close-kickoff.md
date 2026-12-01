---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_104_ONTOLOGY_PRODUCT_WAVE_CLOSE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-104——结 ontology_engine 产品面子模块迁出波；余厚核 keep-observe
scope_in: 记录 F2-92..103 已迁清单；宣告本波结束；留核列表
scope_out: 不整包迁 ontology_engine；不迁 data_source/engine/graph_index 等；不宣称 Q3
owner: 朱向群
version: 1.0
---

# Phase F2-104 启动纪要 — ontology_engine 产品面波收口

> 规划：F2-91 scout 后 F2-92..103 已将清晰产品/评测/运维面子模块迁入 `apps/evaluation`；本切片收口。

## 1. 已迁（F2-92..103）

| 原路径 | canonical |
|--------|-----------|
| knowledge_gap_detector | `apps/evaluation/knowledge_gap_detector` |
| sirg_auditor / audit_rules | `sirg_auditor` / `audit_rules` |
| knowledge_synthesis | `knowledge_synthesis` |
| rule_prompt / rule_designer | `rule_prompt` / `rule_designer` |
| class_mapper / relation_mapper / property_extractor | 同名 apps/evaluation |
| document_parser / graph_importer | 同名 |
| cleanup / datasource_status / triple_scanner | 同名 |
| ontology_branch | `ontology_branch` |

## 2. 本切片决议

| 项 | 决议 |
|----|------|
| 处置 | **结波**：清晰产品面子模块迁出完成 |
| 保留观察 | `engine` / `graph_index` / `state_machine` / `state_history` / `approval` / `action_registry` / `builtin_*` / `business_event_bridge` / `entity_resolver` / `graph_traversal` / `traversal_cache` / `sharded_graph` / `triple_store` / `graph_inference` / `run_context_builder` / **`data_source`（厚耦合另立项）** |
| 兼容 | harness 对应文件均为薄 shim |

**验收**：本文件落盘；allowlist 标注 F2-92..103 + F2-104 收口；不宣称厚包迁完。

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
