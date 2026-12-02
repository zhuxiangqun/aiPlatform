---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_BUILDER_RUNTIME_FIX_DEPLOY_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: builder execute/evidence/rebuild/fix/test/runtime/deploy/sign Session notes
scope_in: builder.projects.execute_skill|evidence_metrics|rebuild|fix|resume|test|regenerate|fix_from_report|locate_max_error|generate_hypotheses|run_report|update_artifact|export_pi_bundle|deploy_to_app|runtime_*|sign；builder.agent_insights.refresh；单测
scope_out: batch-delete；files.upload；pipeline /run；物理双机
owner: 朱向群
version: 1.0
---

# Phase builder-runtime-fix-deploy-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `builder.projects.execute_skill` / `evidence_metrics` | CoreFacade note |
| `builder.projects.rebuild` / `fix` / `resume` / `test` / `regenerate` | CoreFacade note |
| `builder.projects.fix_from_report` / `locate_max_error` / `generate_hypotheses` / `run_report` | CoreFacade note |
| `builder.projects.update_artifact` / `export_pi_bundle` / `deploy_to_app` / `sign` | CoreFacade note |
| `builder.projects.runtime_launch|stop|smoke|real_tests|auto_repair` | CoreFacade note |
| `builder.agent_insights.refresh` | CoreFacade note |
| 单测 | `test_builder_runtime_fix_deploy_session_note.py` |
| Q4 | 已达标（物理双机非硬条件）；本切片继续 default-path peel |
