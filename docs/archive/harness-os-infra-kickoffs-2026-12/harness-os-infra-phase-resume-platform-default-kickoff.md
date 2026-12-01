---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_RESUME_PLATFORM_DEFAULT_KICKOFF
last_reviewed: 2026-12-01
status: archived
authority: supporting
purpose: 平台侧 resume 默认登记 Session；诊断 exec 默认面含 infra.exec
scope_in: CoreFacade.note_external_resume / get_infra_exec_health；builder/org；diagnostics exec backends
scope_out: 不宣称 Q4/Q6 达标；不删 legacy drivers
owner: 朱向群
version: 1.0
---

# Phase resume-platform-default 启动纪要

## 1. 决议

| 项 | 决议 |
|----|------|
| Builder / Org resume | 经 `CoreFacade.note_external_resume` 登记 |
| `/diagnostics/exec/backends` | 返回 `infra_exec` + `default_path=infra.exec`；legacy 仅对照 |
| Q 状态 | Q4/Q6 **仍部分** |

## 2. 证据

```bash
PYTHONPATH=aiPlat-core:aiPlat-infra python3 -m pytest \
  aiPlat-core/core/tests/unit/test_harness/test_infra_exec_health_facade.py -q
```
