---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_BUILDER_RUNTIME_ROLLBACK_REPLAY_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: builder runtime/regenerate/merge + gate/learning rollback + approvals.replay 登记 Session
scope_in: builder.runtime.launch/stop/smoke/real_tests/auto_repair；builder.regenerate_stage；builder.merge_apply；governance.gate_policies.rollback；learning.releases.rollback；platform.approvals.replay；单测
scope_out: 不宣称 Q4 达标；跳过 jobs_api/prompts.run_template 薄代理与纯配置门
owner: 朱向群
version: 1.0
---

# Phase builder-runtime-rollback-replay-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `builder.runtime.launch/stop/smoke/real_tests/auto_repair` | service `_note_builder_runtime` → CoreFacade |
| `builder.regenerate_stage` | `note_external_resume`（accepted/conflict） |
| `builder.merge_apply` | 成功 applied 后 note |
| `governance.gate_policies.rollback` | `note_external_resume` |
| `learning.releases.rollback` | `note_external_resume` |
| `platform.approvals.replay` | 已批准后、分派前 note |
| 单测 | `test_builder_runtime_rollback_replay_session_note.py` |
| Q4 | **仍部分** |
