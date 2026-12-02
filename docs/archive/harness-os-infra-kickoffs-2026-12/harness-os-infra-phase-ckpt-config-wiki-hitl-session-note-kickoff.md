---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_CKPT_CONFIG_WIKI_HITL_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: runs checkpoint request/resolve/redo · config-registry publish/rb · wiki generate-domain/rollback/generate-code · enable handler/impl draft · pipeline hitl direct · workspace.agents.invoke 登记 Session
scope_in: runs.checkpoints.request|resolve|redo；workspace.skills_meta.config_registry.publish|rollback；wiki.generate_domain|rollback|ontology.suggestions.generate_code；workspace.skills.enable_handler_draft；workspace.tools.enable_impl_draft；pipeline.hitl_resolve（direct）；workspace.agents.invoke；单测
scope_out: 不宣称 Q4 达标；跳过 wait_join/runs.wait、dry-run、jobs_api、CRUD 批量、pipeline /run 引擎原生
owner: 朱向群
version: 1.0
---

# Phase ckpt-config-wiki-hitl-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `runs.checkpoints.request` / `resolve` / `redo` | CoreFacade note（`apply` 已在 kickoff 273） |
| `workspace.skills_meta.config_registry.publish|rollback` | CoreFacade note |
| `wiki.generate_domain` / `wiki.rollback` / `wiki.ontology.suggestions.generate_code` | CoreFacade note |
| `workspace.skills.enable_handler_draft` / `workspace.tools.enable_impl_draft` | CoreFacade note |
| `pipeline.hitl_resolve`（direct）/ `workspace.agents.invoke` | CoreFacade note |
| 单测 | `test_ckpt_config_wiki_hitl_session_note.py` |
| Q4 | **仍部分** |
