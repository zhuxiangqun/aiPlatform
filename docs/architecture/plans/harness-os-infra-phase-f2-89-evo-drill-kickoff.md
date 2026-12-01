---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_89_EVO_DRILL_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-89——evo_compute 子模块：drill → apps/evaluation/evo_compute_drill
scope_in: 单文件迁出；harness shim；facade/suite/digital_human canonical
scope_out: 不写生产；结本波清晰 Eval 夹具迁出（honesty 等 keep-observe）
owner: 朱向群
version: 1.0
---

# Phase F2-89 启动纪要 — evo_compute/drill → apps/evaluation

| 项 | 决议 |
|----|------|
| 目标 | `drill.py` → `apps/evaluation/evo_compute_drill.py` |
| 理由 | Human Gate/Canary/回滚离线演练属 Eval 产品面 |
| 兼容 | harness 薄 shim |

## 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
