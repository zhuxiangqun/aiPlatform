---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_EXTRACT_FDE_MEMORY_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: extraction confirm/reject/rebuild/k5 + FDE canary/ingest/evolve + graph webhook + memory capture/sticky + confidence publish 登记 Session
scope_in: fde.extraction.*；fde.canary.rollback；fde.network.evolve；fde.knowledge.ingest_conversations；fde.graph.webhook_ingest；platform.memory.capture/sticky_upsert；fde.confidence.publish；单测
scope_out: 不宣称 Q4 达标；跳过 jobs_api package 代理与 onboarding 纯配置门；GET sticky 只读不 note
owner: 朱向群
version: 1.0
---

# Phase extract-fde-memory-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `fde.extraction.extract/confirm/reject/rebuild_facts/k5_scan` | `_note_extract` → CoreFacade |
| `fde.extraction.resolve_cross_domain` / `rollback_arbitration_edge` / ontology proposal create·approve | `_note_extract` |
| `fde.canary.rollback` / `fde.network.evolve` / `fde.knowledge.ingest_conversations` | CoreFacade note |
| `fde.graph.webhook_ingest` | CoreFacade note |
| `platform.memory.capture` / `sticky_upsert` | CoreFacade note |
| `fde.confidence.publish` | CoreFacade note |
| 单测 | `test_extract_fde_memory_session_note.py` |
| Q4 | **仍部分** |
