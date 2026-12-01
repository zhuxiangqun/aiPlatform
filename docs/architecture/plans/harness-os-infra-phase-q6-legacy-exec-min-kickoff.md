---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q6_LEGACY_EXEC_MIN_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: Q6——legacy ExecDriver 非默认（production/BACKEND→infra.exec）
scope_in: CodeExecutionTool 优先 infra；production_depth exec_via_infra 检查
scope_out: 删除 apps/exec_drivers；不宣称 Q6 达标
owner: 朱向群
version: 1.0
---

# Phase Q6-legacy-exec-min 启动纪要

## 1. 本切片
生产 / `AIPLAT_EXEC_BACKEND` 设置时 `code` 工具优先 `infra.exec`；legacy driver 仅回退。

## 2. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
