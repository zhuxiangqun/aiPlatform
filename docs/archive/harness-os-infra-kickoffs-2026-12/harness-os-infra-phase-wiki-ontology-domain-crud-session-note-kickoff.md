---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_WIKI_ONTOLOGY_DOMAIN_CRUD_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-03
status: archived
authority: supporting
purpose: wiki ontology domain/class/property CRUD + migrate-classify Session notes
scope_in: wiki.ontology.domains.create|update|delete；classes.add|update|delete；properties.add|update|delete；migrate_classify；单测
scope_out: wiki ontology domains verify/scoring；evolve/repair/generate；rules/suggestions create；suite-gate；pipeline /run；prompts.run；物理双机
owner: 朱向群
version: 1.0
---

# Phase wiki-ontology-domain-crud-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `wiki.ontology.domains.create` / `update` / `delete` | CoreFacade note |
| `wiki.ontology.domains.classes.add` / `update` / `delete` | CoreFacade note（delete 仅 force 后） |
| `wiki.ontology.domains.properties.add` / `update` / `delete` | CoreFacade note |
| `wiki.ontology.domains.migrate_classify` | CoreFacade note |
| 单测 | `test_wiki_ontology_domain_crud_session_note.py` |
| Q4 | 已达标（物理双机非硬条件）；本切片继续 default-path peel |
