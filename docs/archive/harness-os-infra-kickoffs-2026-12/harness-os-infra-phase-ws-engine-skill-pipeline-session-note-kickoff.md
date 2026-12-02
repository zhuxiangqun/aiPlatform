---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_WS_ENGINE_SKILL_PIPELINE_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: workspace/engine skill restore·rollback·apply + agent rollback/submit + pipeline resume + snapshot/rule/diag 登记 Session
scope_in: workspace.skills.restore/rollback/apply_quality_fix/submit_for_review；engine.skills.restore/rollback/apply_lint_fix；workspace.agents.apply_quality_fix/rollback/submit_for_review；pipeline.resume；wiki.ontology.snapshot_restore；knowledge_graph.rules.deploy；diagnostics.drift_rebuild/cross_validation；单测
scope_out: 不宣称 Q4 达标；跳过 suite/gate、CRUD create/delete 批量、pipeline_run（引擎原生 Session）、evolution negatives
owner: 朱向群
version: 1.0
---

# Phase ws-engine-skill-pipeline-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `workspace.skills.restore/rollback/apply_quality_fix/submit_for_review` | CoreFacade note |
| `engine.skills.restore/rollback/apply_lint_fix` | CoreFacade note |
| `workspace.agents.apply_quality_fix/rollback/submit_for_review` | CoreFacade note |
| `pipeline.resume` | CoreFacade note |
| `wiki.ontology.snapshot_restore` / `knowledge_graph.rules.deploy` | CoreFacade note |
| `diagnostics.drift_rebuild` / `cross_validation` | CoreFacade note |
| 单测 | `test_ws_engine_skill_pipeline_session_note.py` |
| Q4 | **仍部分** |
