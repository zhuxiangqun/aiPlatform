---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_91_ONTOLOGY_ENGINE_SCOUT_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-91——ontology_engine 产品面子模块迁出波 scout（候选表）；本切片不物理迁出
scope_in: 分类可迁产品面 vs 留核机制；更新 F1 allowlist/BOUNDARY；拟定 F2-92+ 首刀
scope_out: 不整包迁 ontology_engine；不物理 relocate；不宣称 Q3/relocate-done；不动 knowledge/ 厚包
owner: 朱向群
version: 1.0
---

# Phase F2-91 启动纪要 — ontology_engine 产品面 scout

> 规划：F2-90 已结 evo Eval 夹具波。按 F2-22「厚包按子模块立项」，本切片开 **ontology_engine** 迁出波——**仅出候选表**，对齐 kpipe F2-49 开波方式。

## 1. 本切片决议

| 项 | 决议 |
|----|------|
| 目标 | `ontology_engine/` → **scout-only**：两张表（可迁产品面 / 留核） |
| 包级 | 仍 **keep-observe（partial）**；未宣称任何子模块 relocate-done |
| 物理迁出 | **无**（F2-92 起按表逐项立项） |
| 默认 canonical | `apps/evaluation`（与 kpipe 产品面一致）；`document_parser` 可评估 `apps/document` |

**验收**：本文件落盘；F1 yaml/md + BOUNDARY 标注 F2-91；无代码物理迁出。

## 2. 可迁产品面（候选；F2-92+ 逐项）

| 模块 | 行量约 | 理由（产品/评测/运维面） | 状态 |
|------|--------|--------------------------|------------|
| `knowledge_gap_detector` | ~152 | 缺口检测；maturity/wiki/diagnostics 消费 | **F2-92 已迁** |
| `sirg_auditor` | ~108 | 推理链 vs 规则一致性审计 | **F2-93 已迁** |
| `audit_rules` | ~76 | 域无关审计算子引擎（评测/门禁面） | **F2-94 已迁** |
| `knowledge_synthesis` | ~257 | Graph→Wiki 合成（产品生成面） | **已迁（F2-95..103）** |
| `rule_designer` / `rule_prompt` | ~327 / ~132 | NL→推理规则设计与提示（产品设计面） | **已迁（F2-95..103）** |
| `class_mapper` / `relation_mapper` / `property_extractor` | ~192 / ~188 / ~178 | 文本→本体映射/关系/属性抽取（对齐 kpipe extractor 产品面） | **已迁（F2-95..103）** |
| `document_parser` | ~886 | 多格式解析→StructuredChunk（可评估 `apps/document`） | **已迁（F2-95..103）** |
| `graph_importer` | ~406 | CSV/GraphML 导入工具面 | **已迁（F2-95..103）** |
| `ontology_branch` | ~705 | 分支/合并协作面（对齐 kpipe scenario_branch） | **已迁（F2-95..103）** |
| `cleanup` | ~149 | 图谱批维护运维面 | **已迁（F2-95..103）** |
| `datasource_status` | ~332 | 连接器健康看板 | **已迁（F2-95..103）** |
| `triple_scanner` | ~194 | AGENT/SKILL/Pipeline 跨图扫描工具面 | **已迁（F2-95..103）** |

## 3. 留核机制（keep-observe；本波不迁）

| 模块 | 理由 |
|------|------|
| `engine` / `graph_index` | 本体编排 + 图权威存储 |
| `state_machine` / `state_history` / `approval` | 生命周期与审批状态机 |
| `action_registry` / `builtin_actions` / `builtin_handlers` / `business_event_bridge` | Action 执行管线与事件增量写图 |
| `entity_resolver` | 实体消歧合并（运行时核） |
| `graph_traversal` / `traversal_cache` / `sharded_graph` | 图遍历与分片查询机制 |
| `triple_store` | 跨图三元组存储查询 |
| `graph_inference` | 规则推理写边（机制；产品面是 rule_designer） |
| `run_context_builder` | RunContext 从图注入（Loop/syscall 侧） |
| `data_source` | 厚耦合（engine / fact_ledger / facade）；**另立项复核**，不进首波 |

## 4. 非本切片

- F2-92+ 物理 relocate（须另 kickoff）
- `knowledge/` 厚包 scout
- 整包 `ontology_engine` relocate-done / 满季 F5

## 5. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
