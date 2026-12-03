---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q2_CI_HOST_MIN_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q2——CI runner（ubuntu-latest）当真主机验真杀 hand
scope_in: AIPLAT_Q2_CI_HOST；ci_host marker；workflow q2-ci-host.yml
scope_out: 专用自托管物理机；不宣称 Q2 达标
owner: 朱向群
version: 1.0
---

# Phase Q2-ci-host-min 启动纪要

## 1. 本切片
CI runner 作 host：`spawn_hand` → `kill_exec_hand` → brain 活 / hand 死 → 归因 hand → 写回执。

## 2. 证据
- `test_q2_ci_host_min.py`（`-m ci_host`；需 `AIPLAT_Q2_CI_HOST=1`）
- `scripts/ops_q2_ci_host_check.sh`
- `.github/workflows/q2-ci-host.yml`

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
