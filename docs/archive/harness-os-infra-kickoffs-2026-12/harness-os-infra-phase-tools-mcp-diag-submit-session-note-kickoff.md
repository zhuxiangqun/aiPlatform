---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_TOOLS_MCP_DIAG_SUBMIT_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: tools/mcp/packages submit·export · capability rescan · diagrams · loop triggers · semantic/model_audit/diag_repo · agents feedback · compat promote · generate-examples · workflow submit · checkpoint apply 登记 Session
scope_in: tools/mcp/workspace.packages submit_for_review；workspace.packages.export；capability_admin.rescan；diagrams.generate；wiki.loop_triggers.register；wiki.semantic_suggestions.generate；model_audit.generate_report；diagnostics.repo.tests_run；agents.feedback.submit；compat.eval.promote_agent/subject_capability；workspace/engine/workspace.agents generate_execution_examples；workflow.templates.submit_for_review；runs.checkpoints.apply；单测
scope_out: 不宣称 Q4 达标；跳过 wait_join 轮询、jobs_api、onboarding set_*/config、suite/gate、pipeline_run 引擎原生、CRUD 批量
owner: 朱向群
version: 1.0
---

# Phase tools-mcp-diag-submit-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `tools/mcp/workspace.packages.submit_for_review` + `workspace.packages.export` | CoreFacade note |
| `capability_admin.rescan` / `diagrams.generate` / `wiki.loop_triggers.register` | CoreFacade note |
| `wiki.semantic_suggestions.generate` / `model_audit.generate_report` / `diagnostics.repo.tests_run` | CoreFacade note |
| `agents.feedback.submit` / `compat.eval.promote_*` | CoreFacade note |
| `*.generate_execution_examples` / `workflow.templates.submit_for_review` / `runs.checkpoints.apply` | CoreFacade note |
| 单测 | `test_tools_mcp_diag_submit_session_note.py` |
| Q4 | **仍部分** |
