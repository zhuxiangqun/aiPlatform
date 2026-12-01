---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_176_KPIPE_FACT_LEDGER_EVAL_SUITES_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-176——fact_ledger 无 I/O 评测套件首刀（N01 vendor matrix）→ apps/evaluation
scope_in: run_datasource_vendor_matrix_suite + 常量；harness 再导出
scope_out: 不迁 ledger-bound run_*_suite / FactLedger / unified_query_gateway
owner: 朱向群
version: 1.0
---

# Phase F2-176 启动纪要 — fact_ledger eval suites（N01 首刀）

> F2-175 后剩余 suite 多为 ledger-bound。本切片只迁 **唯一纯** `run_datasource_vendor_matrix_suite`。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | → `apps/evaluation/fact_ledger_eval_suites.py` |
| 兼容 | harness `fact_ledger` 再导出 |
| 后续 | 其它 `run_*_suite` 仍观察（强耦合 FactLedger） |

## 2. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
