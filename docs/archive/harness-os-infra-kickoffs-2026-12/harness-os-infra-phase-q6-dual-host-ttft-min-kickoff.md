---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q6_DUAL_HOST_TTFT_MIN_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q6——双 host TTFT APM 对照（list_ttft_host_apm）
scope_in: host_id stamp；apm/ttft/{host}/；list_ttft_host_apm；remote_stub 夹具
scope_out: 物理双机进程；不宣称 Q6 达标
owner: 朱向群
version: 1.0
---

# Phase Q6-dual-host-ttft-min

## 1. 本切片
两 `AIPLAT_HOST_ID` 对同 session 写 TTFT APM（host 子目录）；`list_ttft_host_apm` 可对照。

## 2. 证据
- `test_q6_dual_host_ttft_min.py`
- `exec_adapter.list_ttft_host_apm` / `core_facade.list_ttft_host_apm`

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
