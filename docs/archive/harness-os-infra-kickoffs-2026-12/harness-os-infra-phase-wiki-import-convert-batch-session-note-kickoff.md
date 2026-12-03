---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_WIKI_IMPORT_CONVERT_BATCH_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-03
status: archived
authority: supporting
purpose: wiki import/convert/batch/clean/seed/backfill/active-synthesis Session notes
scope_in: wiki.import_docs_dir；wiki.convert_from_kb；wiki.batch_atomize；wiki.clean_stale_references；wiki.seed_instances；wiki.backfill_evidence；wiki.active_synthesis；单测
scope_out: verify/scoring；pipeline ship/self-harness；suite-gate；prompts.run；物理双机；本刀后停 peel
owner: 朱向群
version: 1.0
---

# Phase wiki-import-convert-batch-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `wiki.import_docs_dir` / `convert_from_kb` | CoreFacade note |
| `wiki.batch_atomize` / `clean_stale_references` / `seed_instances` / `backfill_evidence` | CoreFacade note |
| `wiki.active_synthesis` | CoreFacade note |
| 单测 | `test_wiki_import_convert_batch_session_note.py` |
| Q4 | 已达标；本切片为 wiki 残面 peel（停前第 2 刀，之后停） |
