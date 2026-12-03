---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q3_F1_UNLISTED_GATE_MIN_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q3/F——pytest 夹具门禁 unlisted_hits=0（非整季）
scope_in: test_q3_f1_unlisted_gate_min；check_f1_harness_residual.measure
scope_out: season_day≥90 退出；宣称 Q3 达标
owner: 朱向群
version: 1.0
---

# Phase Q3-f1-unlisted-gate-min

## 1. 本切片
将 `check_f1_harness_residual` 的 `unlisted_hits==0` 固化为 pytest 夹具（与 `--fail-on-unlisted` 同语义）；`season_day≪90` 仍不宣称达标。

## 2. 证据
- `test_q3_f1_unlisted_gate_min.py`

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
