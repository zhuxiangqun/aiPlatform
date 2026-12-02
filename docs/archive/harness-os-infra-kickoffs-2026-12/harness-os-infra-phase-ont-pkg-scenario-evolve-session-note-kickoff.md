---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_ONT_PKG_SCENARIO_EVOLVE_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: ontology package publish/rollback + scenario merge + evolve approve/reject/rb + graph import + garden/merge + memory import + kmig drill + slice ingest + prompt rollback 登记 Session
scope_in: fde.ontology_package.*；fde.scenarios.request/approve_merge；fde.evolve.approve/reject/rollback；fde.graph.import；fde.knowledge.garden；fde.branches.merge；platform.memory.import；fde.knowledge_migration.rollback_drill；fde.slice.evidence_ingest*；prompt.templates.*rollback；单测
scope_out: 不宣称 Q4 达标；跳过 jobs_api package 代理与 builder 薄代理 / onboarding 纯配置门
owner: 朱向群
version: 1.0
---

# Phase ont-pkg-scenario-evolve-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `fde.ontology_package.publish` / `rollback` | CoreFacade note |
| `fde.scenarios.request_merge` / `approve_merge` | CoreFacade note |
| `fde.evolve.approve` / `reject` / `rollback` | CoreFacade note（apply 已有） |
| `fde.graph.import` | CoreFacade note |
| `fde.knowledge.garden` / `fde.branches.merge` | CoreFacade note |
| `platform.memory.import` | CoreFacade note |
| `fde.knowledge_migration.rollback_drill` | CoreFacade note |
| `fde.slice.evidence_ingest` / `evidence_ingest_jsonl` | CoreFacade note |
| `prompt.templates.release_rollback` / `rollback` | CoreFacade note |
| 单测 | `test_ont_pkg_scenario_evolve_session_note.py` |
| Q4 | **仍部分** |
