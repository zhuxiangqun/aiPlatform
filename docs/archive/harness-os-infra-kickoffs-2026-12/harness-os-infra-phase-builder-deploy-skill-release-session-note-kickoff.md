---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_BUILDER_DEPLOY_SKILL_RELEASE_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: builder deploy/execute_skill/rebuild/rollback_prd/migration/release + team sources + marketplace install 登记 Session
scope_in: builder.deploy_to_app；execute_skill；rebuild_project；rollback_prd；apply/rollback_migration；create_release；team_harness.sources_apply；platform.skills.marketplace_install；单测
scope_out: 不宣称 Q4 达标；跳过 authz-pilot 门与纯配置 onboarding；jobs_api 薄代理仍跳过
owner: 朱向群
version: 1.0
---

# Phase builder-deploy-skill-release-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `builder.deploy_to_app` | 门控通过后 `note_external_resume` |
| `builder.execute_skill` | 入口 `_note_builder_runtime` |
| `builder.rebuild_project` / `rollback_prd` | `_note_builder_runtime` |
| `builder.apply_migration` / `rollback_migration` / `create_release` | mixin 经 `_note_builder_runtime` |
| `builder.team_harness.sources_apply` | HTTP 路由 note |
| `platform.skills.marketplace_install` | install 成功后 note |
| 单测 | `test_builder_deploy_skill_release_session_note.py` |
| Q4 | **仍部分** |
