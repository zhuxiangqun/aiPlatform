---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q6_EXEC_REMAP_MARKERS_MIN_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q6——生产 remap 写入 TTFT markers 可审计
scope_in: ensure_exec_handle requested_backend/remapped_from_local；SessionHarness 展示
scope_out: 物理双机；不宣称 Q6 达标
owner: 朱向群
version: 1.0
---

# Phase Q6-exec-remap-markers-min

## 1. 本切片
生产/FORBID 将 `embedded|local` 改远程时，session TTFT markers 记录 `requested_backend` + `remapped_from_local`；诊断 UI 可读。

## 2. 证据
- `test_q6_exec_remap_markers_min.py`
- `exec_adapter.ensure_exec_handle` markers
- `SessionHarness` marker 行

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
