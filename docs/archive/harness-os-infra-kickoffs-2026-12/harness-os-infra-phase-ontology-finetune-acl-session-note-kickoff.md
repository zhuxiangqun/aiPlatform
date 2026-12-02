---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_ONTOLOGY_FINETUNE_ACL_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-03
status: archived
authority: supporting
purpose: ontology domain CRUD/class.delete + finetune datasets/jobs + graph ACL put/delete Session notes
scope_in: ontology_editor.domain.create|update|delete；ontology_editor.class.delete；finetune.datasets.create|update|delete；finetune.jobs.create|cancel；fde.graph.acl.entity.put|delete；fde.graph.acl.field.put|delete；单测
scope_out: suite-gate；pipeline /run；prompts.run；物理双机；create_graph_entity 多分支 demo seed
owner: 朱向群
version: 1.0
---

# Phase ontology-finetune-acl-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `ontology_editor.domain.create` / `update` / `delete` | CoreFacade note |
| `ontology_editor.class.delete` | CoreFacade note |
| `finetune.datasets.create` / `update` / `delete` | CoreFacade note |
| `finetune.jobs.create` / `cancel` | CoreFacade note |
| `fde.graph.acl.entity.put` / `delete` | CoreFacade note |
| `fde.graph.acl.field.put` / `delete` | CoreFacade note |
| 单测 | `test_ontology_finetune_acl_session_note.py` |
| Q4 | 已达标（物理双机非硬条件）；本切片继续 default-path peel |
