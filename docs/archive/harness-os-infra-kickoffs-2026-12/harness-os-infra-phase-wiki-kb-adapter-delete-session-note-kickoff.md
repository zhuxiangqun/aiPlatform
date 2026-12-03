---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_WIKI_KB_ADAPTER_DELETE_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-03
status: archived
authority: supporting
purpose: wiki pages/collections/ingest/curate/evolve + knowledge delete + adapters delete/model Session notes
scope_in: wiki.pages.create|delete；wiki.collections.create|delete；wiki.ingest.text|url|reparse；wiki.curate；wiki.index_md；wiki.evolve；wiki.maintain.fts_rebuild；knowledge.collections.delete；knowledge.documents.delete；adapters.delete；adapters.models.update|delete；单测
scope_out: wiki ontology domains 大面其余 mutate（后续 peel）；suite-gate；pipeline /run；prompts.run；物理双机；jobs_api thin
owner: 朱向群
version: 1.1
---

# Phase wiki-kb-adapter-delete-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `wiki.pages.create` / `delete` | CoreFacade note |
| `wiki.collections.create` / `delete` | CoreFacade note |
| `wiki.ingest.text` / `url` / `reparse` | CoreFacade note |
| `wiki.curate` / `index_md` / `evolve` / `maintain.fts_rebuild` | CoreFacade note |
| `knowledge.collections.delete` / `documents.delete` | CoreFacade note |
| `adapters.delete` / `models.update` / `models.delete` | CoreFacade note |
| 单测 | `test_wiki_kb_adapter_delete_session_note.py` |
| Q4 | 已达标（物理双机非硬条件）；本切片继续 default-path peel |
