---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_CONVERSATIONS_POLICY_QUOTA_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: conversations · policy · quota · tenant_policies 登记 Session
scope_in: platform.conversations.create|scope|query|query.stream；platform.policy.snapshot|managed；platform.quota.snapshot；platform.tenant_policies.upsert；单测
scope_out: 跳过 conversations list/get 只读、quota usage 只读、pipeline /run；物理双机/Cluster 仍非本切片
owner: 朱向群
version: 1.0
---

# Phase conversations-policy-quota-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `platform.conversations.create` / `scope` / `query` / `query.stream` | CoreFacade note |
| `platform.policy.snapshot` / `managed` | CoreFacade note |
| `platform.quota.snapshot` | CoreFacade note |
| `platform.tenant_policies.upsert` | CoreFacade note |
| 单测 | `test_conversations_policy_session_note.py` |
| Q4 | ①–④ + dual-home-min 已齐；**物理双机仍待**（STATUS 见 carve-out） |
