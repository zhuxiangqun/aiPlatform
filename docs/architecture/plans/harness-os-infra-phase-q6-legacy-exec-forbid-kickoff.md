---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q6_LEGACY_EXEC_FORBID_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: Q6——FORBID legacy ExecDriver 静默回退 + caller ratchet
scope_in: AIPLAT_FORBID_LEGACY_EXEC；code.py fail-closed；check_legacy_exec_drivers
scope_out: 删除 apps/exec_drivers 树；不宣称 Q6 达标
owner: 朱向群
version: 1.0
---

# Phase Q6-legacy-exec-forbid 启动纪要

## 1. 本切片
`AIPLAT_FORBID_LEGACY_EXEC=1` 或生产 prefer-infra 失败时不得退回 `get_exec_driver`；ratchet 禁新增生产调用者。

## 2. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
