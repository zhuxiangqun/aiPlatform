---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q7_COORD_PROD_GATE_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q7——SubagentCoordinator 独立子路径强制 assert_q7_gold_path
scope_in: coordinator record_child_summary 后 assert；shared_session 不调用
scope_out: 真多 brain 物理编排；不宣称 Q7 达标
owner: 朱向群
version: 1.0
---

# Phase Q7-coord-prod-gate

## 1. 本切片
生产路径：`spawn_child_session(shared=False)` → `record_child_summary` → `assert_q7_gold_path`。`shared_session=True` 永不 assert。

## 2. 证据
- `coordinator.py` 接线
- `test_q7_coordinator_gold_path.py`（独立子 + facade assert）

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
