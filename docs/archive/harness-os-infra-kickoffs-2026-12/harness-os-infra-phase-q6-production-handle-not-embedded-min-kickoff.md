---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q6_PRODUCTION_HANDLE_NOT_EMBEDDED_MIN_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q6——ensure_exec_handle 显式 embedded 在生产下仍改远程
scope_in: ensure_exec_handle；_block_local_hand_under_production；夹具
scope_out: 物理双机；不宣称 Q6 达标
owner: 朱向群
version: 1.0
---

# Phase Q6-production-handle-not-embedded-min

## 1. 本切片
`ensure_exec_handle(..., backend="embedded")` 在 production/FORBID 下仍得到 `remote_stub`/`ssh`（除非 `AIPLAT_ALLOW_EMBEDDED_EXEC=1`）。

## 2. 证据
- `test_q6_production_handle_not_embedded_min.py`

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
