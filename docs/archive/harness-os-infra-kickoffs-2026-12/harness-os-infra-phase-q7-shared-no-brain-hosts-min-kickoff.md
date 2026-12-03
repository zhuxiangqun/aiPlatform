---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q7_SHARED_NO_BRAIN_HOSTS_MIN_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q7——shared_session 不得附着 brain_hosts / 不得 assert_q7
scope_in: SubagentCoordinator shared 路径夹具；SubagentResult.brain_hosts 空
scope_out: 物理双机；不宣称 Q7 达标
owner: 朱向群
version: 1.0
---

# Phase Q7-shared-no-brain-hosts-min

## 1. 本切片
`shared_session=True` 时：`assert_q7_gold_path` 永不调用；`SubagentResult.brain_hosts` 为空（不得冒充 many-brains 金路径）。

## 2. 证据
- `test_q7_shared_no_brain_hosts_min.py`

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
