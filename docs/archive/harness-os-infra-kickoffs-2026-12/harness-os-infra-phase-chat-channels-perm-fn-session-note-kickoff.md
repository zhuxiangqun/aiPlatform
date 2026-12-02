---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_CHAT_CHANNELS_PERM_FN_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: platform chat/channels/permissions · fde.functions.invoke 登记 Session
scope_in: platform.chat.sessions.create|message；platform.channels.create|test|sessions.create|end；platform.permissions.grant|revoke；fde.functions.invoke；单测
scope_out: 不宣称 Q4 达标；跳过 channels delete、link.traverse 只读、prompts.run 薄代理、pipeline /run
owner: 朱向群
version: 1.0
---

# Phase chat-channels-perm-fn-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `platform.chat.sessions.create` / `platform.chat.message` | CoreFacade note |
| `platform.channels.create` / `test` / `sessions.create` / `sessions.end` | CoreFacade note |
| `platform.permissions.grant` / `revoke` | CoreFacade note |
| `fde.functions.invoke` | CoreFacade note |
| 单测 | `test_chat_channels_session_note.py` |
| Q4 | **仍部分** |
