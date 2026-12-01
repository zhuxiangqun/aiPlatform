---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_172_THICK_RESIDUAL_SCOUT_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-172——厚包余核 scout：evo honesty / fact_ledger 可剥 vs 真核
scope_in: 分类表；拟定 F2-173+ 首刀；更新 F1 观察注记
scope_out: 本切片不物理迁出；不整包 relocate-done；不宣称 Q3
owner: 朱向群
version: 1.0
---

# Phase F2-172 启动纪要 — 厚包余核 scout（evo / kpipe）

> 前置：knowledge 外围 F2-165..171 已结；F5-progress 已立。本切片扫 **其它厚包余核**。

## 1. 决议

| 项 | 决议 |
|----|------|
| 目标 | 真核 vs 可剥产品/评测面两表 |
| 物理迁出 | **无**（本切片）；F2-173+ 剥清晰门禁 |
| 包级 | `evo_compute` / `knowledge_pipeline` 仍 **keep-observe** |

## 2. 真核（本波不迁）

| 包 | 代表 | 理由 |
|----|------|------|
| evo_compute | `honesty`、`ga`/`pso`/`gp`/`evolution_engine`、`orchestrator`/`safety`/`budget` | 诚实锁被多算法核依赖；算法/编排机制 |
| knowledge_pipeline | `FactLedger` 类 + 存储/查询热路径；`unified_query_gateway`（依赖 ledger） | 事实账本权威核 |
| ontology_engine | `engine`/`graph_*`/`state_machine`/`data_source` | 本体运行时核（产品面 F2-91..104 已剥） |

## 3. 可剥（F2-173+）

| 模块/簇 | 理由 | 序 |
|---------|------|----|
| fact_ledger **纯 Gateway 契约 + F.1 信封**（无 ledger I/O） | 评测/契约门产品面 | **F2-173** |
| fact_ledger ledger-bound `evaluate_*_gate` / suite | 强耦合存储；后续另立 | 观察 |
| evo 其它机制旁路（live_sources 等） | 非清晰 Eval 夹具 | 观察 |

## 4. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
