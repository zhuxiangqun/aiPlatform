---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_RESUME_SURFACE_DEFAULT_KICKOFF
last_reviewed: 2026-12-01
status: archived
authority: supporting
purpose: 默认路径——resume_from_checkpoint 旁路 ratchet；agents/graphs resume 登记 Session
scope_in: note_external_resume；§91i；agents/graphs HTTP resume
scope_out: 不宣称 Q4 达标；不改 Graph 为 resume_session 金路径；不双机
owner: 朱向群
version: 1.0
---

# Phase resume-surface-default 启动纪要

> 规划：[`harness-os-infra-managed-agents.md`](../../architecture/plans/harness-os-infra-managed-agents.md) Q4 / 默认路径。

## 1. 决议

| 项 | 决议 |
|----|------|
| Pipeline 续跑 | 生产禁止旁路 `resume_from_checkpoint`（仅 `session_events`）；§91i |
| Agent/Graph HTTP resume | `note_external_resume` best-effort 写 Session 事件（无 pipeline run 则跳过） |
| Q4 | **仍部分** |

## 2. 证据

```bash
python3 scripts/check_resume_from_checkpoint_bypass.py
PYTHONPATH=aiPlat-core:aiPlat-infra python3 -m pytest \
  aiPlat-core/core/tests/unit/test_harness/test_note_external_resume.py -q
```
