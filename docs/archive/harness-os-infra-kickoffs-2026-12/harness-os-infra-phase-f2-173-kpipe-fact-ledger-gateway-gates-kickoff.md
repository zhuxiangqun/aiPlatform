---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_173_KPIPE_FACT_LEDGER_GATEWAY_GATES_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-173——fact_ledger 纯 Gateway 契约/F.1 信封 → apps/evaluation/fact_ledger_gateway_gates
scope_in: 剥离无 ledger I/O 的契约门与信封；harness 再导出；caller→canonical
scope_out: 不迁 FactLedger 类；不迁 unified_query_gateway；不迁 ledger-bound gates
owner: 朱向群
version: 1.0
---

# Phase F2-173 启动纪要 — fact_ledger Gateway gates → apps/evaluation

> F2-172 scout 可剥表首刀：纯 Gateway 契约与 F.1 信封。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `validate_gateway_response` / `evaluate_gateway_contract_gate` / 路由轴 / F.1 信封 / `evaluate_unified_query_gateway_gate` → `apps/evaluation/fact_ledger_gateway_gates.py` |
| 兼容 | `harness/knowledge_pipeline/fact_ledger` 再导出；`FactLedger` + `unified_query_gateway` 仍留 harness |
| 默认 canonical | `apps/evaluation` |

## 2. 非本切片

- ledger-bound `evaluate_*_gate` / suite  
- evo honesty（keep-observe）  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
