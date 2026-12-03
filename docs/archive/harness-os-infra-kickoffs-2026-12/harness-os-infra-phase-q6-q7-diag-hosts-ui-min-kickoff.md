---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q6_Q7_DIAG_HOSTS_UI_MIN_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q6/Q7——诊断面暴露 TTFT host_apm 与 brain_hosts（UI）
scope_in: session-ttft.host_apm；session-edges.brain_hosts；SessionHarness UI
scope_out: 物理双机；不宣称 Q6/Q7 达标
owner: 朱向群
version: 1.0
---

# Phase Q6/Q7-diag-hosts-ui-min

## 1. 本切片
- `GET /diagnostics/session-ttft` 返回 `host_apm`（`list_ttft_host_apm`）
- `GET /diagnostics/session-edges` 已含 `brain_hosts`；UI 展示 badge + edge.`host_id`
- SessionHarness：TTFT host APM 表 + brain badges

## 2. 证据
- `test_q6_q7_diag_hosts_min.py`
- `diagnostics.py` / `SessionHarness.tsx`

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
