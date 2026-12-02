---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_META_GRAPH_RUNS_PUBLISH_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: skills_meta publish/rb · graphs execute/step-run · runs spawn/redo/join · packages/skill_packs publish · agents/engine/routing 登记 Session
scope_in: workspace.skills_meta.skill_spec/permissions publish|rollback；graphs.compiled_react.execute；graphs.stage.step_run；runs.children.spawn；runs.nodes.redo；runs.joins.define；packages.publish；skill_packs.publish；agents.rollback；engine.skills.apply_quality_fix/test_trigger/evolution；workspace.skills.apply_lint_fix；routing.learn.apply；wiki.ontology.cleanup_nodes；单测
scope_out: 不宣称 Q4 达标；跳过 suite/gate、pipeline_run 引擎原生、CRUD create/delete 批量、wait_join 轮询超时面
owner: 朱向群
version: 1.0
---

# Phase meta-graph-runs-publish-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `workspace.skills_meta.skill_spec/permissions.publish|rollback` | CoreFacade note |
| `graphs.compiled_react.execute` / `graphs.stage.step_run` | CoreFacade note |
| `runs.children.spawn` / `runs.nodes.redo` / `runs.joins.define` | CoreFacade note |
| `packages.publish` / `skill_packs.publish` | CoreFacade note |
| `agents.rollback` / `engine.skills.*` / `workspace.skills.apply_lint_fix` | CoreFacade note |
| `routing.learn.apply` / `wiki.ontology.cleanup_nodes` | CoreFacade note |
| 单测 | `test_meta_graph_runs_publish_session_note.py` |
| Q4 | **仍部分** |
