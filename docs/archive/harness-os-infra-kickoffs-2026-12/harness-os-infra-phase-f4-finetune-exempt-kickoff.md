---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F4_FINETUNE_EXEMPT_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F4——apps/finetune transformers 永久豁免（非债务）
scope_in: check_f4_layer_guards _PERMANENT_PREFIXES；baseline 注释
scope_out: 把 finetune 训练库迁 infra；不宣称 F4 零豁免
owner: 朱向群
version: 1.0
---

# Phase F4-finetune-exempt 启动纪要

## 1. 本切片
训练应用 `core/apps/finetune/` 允许直载 `transformers`；守卫前缀永久放行，baseline 不再列「待清债」路径。

## 2. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
