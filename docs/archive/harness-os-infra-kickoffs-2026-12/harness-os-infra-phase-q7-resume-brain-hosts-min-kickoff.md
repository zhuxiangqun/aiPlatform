---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q7_RESUME_BRAIN_HOSTS_MIN_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q7——resume_session 附着 _brain_hosts
scope_in: resume_session 输出 _brain_hosts；夹具
scope_out: 物理双机进程；不宣称 Q7 达标
owner: 朱向群
version: 1.0
---

# Phase Q7-resume-brain-hosts-min

## 1. 本切片
`resume_session` 在子边视图上增加 `_brain_hosts`（与 `_child_summaries` / `_q7_gold_path_satisfied` 并列）。

## 2. 证据
- `test_q7_resume_brain_hosts_min.py`

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
