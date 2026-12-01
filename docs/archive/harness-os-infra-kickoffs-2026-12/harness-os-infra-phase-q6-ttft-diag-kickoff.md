---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q6_TTFT_DIAG_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: Q6——session TTFT 诊断面（CoreFacade + /diagnostics/session-ttft）
scope_in: get_session_ttft_markers；diagnostics 路由；夹具
scope_out: 全链路 APM/Prometheus 产品化；不宣称 Q6 达标
owner: 朱向群
version: 1.0
---

# Phase Q6-TTFT-diag 启动纪要

## 1. 本切片
| 项 | 落点 |
|----|------|
| 门面 | `get_session_ttft_markers` |
| API | `GET /diagnostics/session-ttft` |

## 2. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
