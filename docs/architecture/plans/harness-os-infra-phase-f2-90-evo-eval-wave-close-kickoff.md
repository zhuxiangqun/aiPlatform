---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_90_EVO_EVAL_WAVE_CLOSE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-90——结 evo_compute Eval 夹具迁出波；余 thick keep-observe
scope_in: 记录 F2-78..89 已迁清单；宣告本波结束；honesty/algo 核 keep-observe
scope_out: 不整包迁 evo_compute；不宣称 G*/E2 complete；不迁 evolution_engine/ga/pso 等
owner: 朱向群
version: 1.0
---

# Phase F2-90 启动纪要 — evo Eval 夹具波收口

> 规划：F2-78..89 已将清晰 Eval/套件/门禁夹具迁入 `apps/evaluation`；本切片收口，不继续大爆炸。

## 1. 已迁（F2-78..89）

| 原路径 | canonical |
|--------|-----------|
| suite / baseline / exit_readiness | `evo_compute_suite` / `_baseline` / `_exit_readiness` |
| deepen_closeout / deepen_signoff | `evo_compute_deepen_closeout` / `_deepen_signoff` |
| coverage / regression | `evo_compute_coverage` / `_regression` |
| holdout_dataset / holdout | `evo_compute_holdout_dataset` / `_holdout` |
| negatives_suite / battery / drill | `evo_compute_negatives_suite` / `_battery` / `_drill` |

## 2. 本切片决议

| 项 | 决议 |
|----|------|
| 处置 | **结波**：清晰 Eval 夹具迁出完成 |
| 保留观察 | `honesty`（多算法核依赖的诚实锁）、`live_sources`/`loops_l4`/`human_gate_audit`/`partition_guard` 等机制侧、以及 ga/pso/gp/ais/budget/safety/orchestrator/evolution_engine |
| 兼容 | harness 对应文件均为薄 shim；`__init__` 惰性再导出 |

**验收**：本文件落盘；allowlist 标注 F2-78..89 + F2-90 收口；不宣称厚包迁完。

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
