---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_88_EVO_BATTERY_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-88——evo_compute 子模块：battery → apps/evaluation/evo_compute_battery
scope_in: 单文件迁出；harness shim；facade/suite canonical；__init__ 惰性改 apps
scope_out: 不宣称 g1_complete；不迁 drill/algorithm 核
owner: 朱向群
version: 1.0
---

# Phase F2-88 启动纪要 — evo_compute/battery → apps/evaluation

| 项 | 决议 |
|----|------|
| 目标 | `battery.py` → `apps/evaluation/evo_compute_battery.py` |
| 理由 | 三试点 DE/ES 电池属 Eval 产品面 |
| 兼容 | harness shim；`__init__` `_BATTERY_EXPORTS` → apps |

## 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
