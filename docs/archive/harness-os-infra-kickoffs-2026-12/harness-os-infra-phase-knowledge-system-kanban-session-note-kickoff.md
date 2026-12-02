---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_KNOWLEDGE_SYSTEM_KANBAN_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: knowledge reindex/document · system heal/self-check · named workspaces · kanban tasks · learning compile/complete · MoA override · runs.undo 登记 Session
scope_in: knowledge.collections.reindex；knowledge.documents.create；system.heal|self_check；named_workspaces.create；kanban.tasks.create|status；wiki.learning.chapter.compile|complete；adapters.model_override.moa；runs.undo（queued）；单测
scope_out: 不宣称 Q4 达标；跳过 wait_join、sql query 只读、CRUD 批量、pipeline /run 引擎原生、jobs_api
owner: 朱向群
version: 1.0
---

# Phase knowledge-system-kanban-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `knowledge.collections.reindex` / `knowledge.documents.create` | CoreFacade note |
| `system.heal` / `system.self_check` | CoreFacade note |
| `named_workspaces.create` | CoreFacade note |
| `kanban.tasks.create` / `kanban.tasks.status` | CoreFacade note |
| `wiki.learning.chapter.compile|complete` | CoreFacade note |
| `adapters.model_override.moa` / `runs.undo` | CoreFacade note |
| 单测 | `test_knowledge_system_kanban_session_note.py` |
| Q4 | **仍部分** |
