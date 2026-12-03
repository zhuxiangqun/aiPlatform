---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q7_GOLD_GATE_MIN_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q7——assert_q7_gold_path 硬门（独立过 / 共享不过）
scope_in: assert_q7_gold_path；CoreFacade 出口；单元夹具
scope_out: 不宣称 Q7 达标（物理多机 / 生产多 brain 仍待）
owner: 朱向群
version: 1.0
---

# Phase Q7-gold-gate-min 启动纪要

## 1. 本切片
`assert_q7_gold_path(session_id)`：独立 spawn+summary 返回视图；`shared_session=True` 永远抛 `q7_gold_path_not_satisfied`。

## 2. 证据
- `session_events.assert_q7_gold_path` + `core_facade.assert_q7_gold_path`
- `test_q7_gold_gate_min.py`

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
