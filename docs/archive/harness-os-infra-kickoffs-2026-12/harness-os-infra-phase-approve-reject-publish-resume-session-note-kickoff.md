---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_APPROVE_REJECT_PUBLISH_RESUME_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: approvals.reject / org resume·draft / workflows publish·restore / learning.publish 登记 Session
scope_in: platform.approvals.reject；org.runs.resume；org.skills.draft_approve/reject；workflows.publish_version/restore_version；learning.releases.publish；单测
scope_out: 不宣称 Q4 达标；跳过 jobs_api package 代理与 prompts.run_template 薄代理；builder approve/reject 另切片
owner: 朱向群
version: 1.0
---

# Phase approve-reject-publish-resume-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `platform.approvals.reject` | `note_external_resume` via CoreFacade |
| `org.runs.resume` | `note_external_resume` |
| `org.skills.draft_approve` / `draft_reject` | `note_external_resume` |
| `workflows.publish_version` / `restore_version` | `note_external_resume`（publish 双路径合并后统一 note） |
| `learning.releases.publish` | `note_external_resume` |
| 单测 | `test_approve_reject_publish_resume_session_note.py` |
| Q4 | **仍部分** |
