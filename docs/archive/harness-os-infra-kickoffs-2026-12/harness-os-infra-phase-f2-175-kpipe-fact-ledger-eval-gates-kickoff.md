---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_175_KPIPE_FACT_LEDGER_EVAL_GATES_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-175——fact_ledger 纯 evaluate_*_gate 门槛聚合 → apps/evaluation/fact_ledger_eval_gates
scope_in: 13 个 suite 回执门槛门；harness 再导出；Facade/registry → canonical
scope_out: 不迁 FactLedger / run_*_suite / unified_query_gateway；不宣称 N* certified
owner: 朱向群
version: 1.0
---

# Phase F2-175 启动纪要 — fact_ledger eval gates → apps/evaluation

> F2-172/174 观察项：纯门槛聚合（无 ledger I/O）。本切片迁出。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | 13×`evaluate_*_gate` → `apps/evaluation/fact_ledger_eval_gates.py` |
| 兼容 | `harness/.../fact_ledger` 再导出；`run_*_suite` 仍留 harness |
| 默认 canonical | `apps/evaluation` |

## 2. 非本切片

- `run_*_suite` 迁出（F2-176+ 另立）  
- evo honesty / FactLedger 类  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
