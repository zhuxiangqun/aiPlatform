---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_14_TOOLS_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-14——harness/tools 决议：toolsets 留内核（keep-observe），实现已在 apps/tools
scope_in: 更新 F1 disposition；BOUNDARY 说明；syscall caller 路径确认
scope_out: 不宣称 Q3 达标；不物理迁 toolsets；不改工具实现语义
owner: 朱向群
version: 1.0
---

# Phase F2-14 启动纪要 — tools/toolsets keep-observe

> 规划：Phase F2。前置：F2-1..13；`core/apps/tools` 已承载具体 Tool 实现。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 现状 | harness 仅 `toolsets.py`（+ 包 docstring）；实现全在 `apps/tools` |
| 处置 | **keep-observe**（非 relocate） |
| 理由 | `resolve_toolset` / `check_workspace_gate` 被 `syscalls/{tool,agent,skill}` 与 loop 强制调用，属运行时治理，不是业务 Tool |
| 对照 | 与 F1 allowlist 中 `syscalls` / `infrastructure/gates` 同层意图 |

**验收**：F1 yaml/md 标注 keep-observe；BOUNDARY 写明「仅 toolsets」；既有 toolset 单测绿。

## 2. 非本切片

- 把 toolsets 并入 `infrastructure/gates`（可远期 consolidate）  
- 改 DEFAULT_TOOLSETS 策略内容  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
