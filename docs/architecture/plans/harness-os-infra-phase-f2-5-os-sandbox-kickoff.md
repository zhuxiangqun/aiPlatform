---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_5_OS_SANDBOX_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: F2-5 / C5 续——os_sandbox 物理迁 infra.exec（A2-01/10）
scope_in: 模块迁到 infra/exec/os_sandbox.py；harness 留 shim；adapter 改 canonical；allowlist/STATUS
scope_out: 不删 shim；不宣称 Q3 达标；不改 facade/depth keep 探针语义
owner: 朱向群
version: 1.0
---

# Phase F2-5 启动纪要 — os_sandbox → infra.exec

> 前置：C5① wrap；根散落 F2-1..4。规划 C5「物理迁」与 A2-01/10。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `harness/infrastructure/os_sandbox.py` → `infra/exec/os_sandbox.py` |
| 兼容 | harness 路径薄 re-export shim |
| Adapter | `wrap_os_sandbox_cmd` 直引 `infra.exec.os_sandbox` |
| 守卫 | shim + adapter 仍在 allowlist；SCAN 仍仅 core |

**验收**：`check_exec_isolation_bypass.py --ci` 0 error；`test_os_sandbox` / C5① 测绿。

## 2. 非本切片

- 删 harness shim  
- facade / production_depth 迁出 keep  
- Q3「达标」  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
