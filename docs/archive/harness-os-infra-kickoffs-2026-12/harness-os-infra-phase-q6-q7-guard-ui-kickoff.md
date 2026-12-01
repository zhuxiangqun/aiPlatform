---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q6_Q7_GUARD_UI_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: Q6/Q7——F4+legacy 守卫接线、生产 FORBID、multi-child、diag UI-min
scope_in: architecture_guard §91f/§91g；production_depth FORBID；DeprecationWarning；multi-child 夹具；SessionHarness UI
scope_out: 删光 exec_drivers；APM；宣称 Q6/Q7 达标
owner: 朱向群
version: 1.0
---

# Phase Q6/Q7 guard+UI-min 启动纪要

## 1. 本切片
1. `check_f4_layer_guards` / `check_legacy_exec_drivers` 接入 `architecture_guard.sh` §91f/§91g  
2. 生产 depth **强制** `AIPLAT_FORBID_LEGACY_EXEC=1`；`get_exec_driver` DeprecationWarning  
3. Q7 multi-child parallel 夹具  
4. 管理端 `/diagnostics/session-harness`（TTFT + edges）

## 2. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
