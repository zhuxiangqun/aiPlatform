---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_16_ARENA_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-16——harness/arena 迁出至 core/apps/eval/arena（Eval 产品面）
scope_in: DarwinArena/regression/benchmarks → apps/eval/arena；harness shim；facade 改 canonical
scope_out: 不宣称 Q3 达标；不迁 practice/decision_shadow；不改 Elo/回归语义
owner: 朱向群
version: 1.0
---

# Phase F2-16 启动纪要 — arena → apps/eval/arena

> 规划：Phase F2 keep-observe 续。前置：F2-15 finance→value。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `harness/arena/` → `core/apps/eval/arena/` |
| 理由 | 多 Agent 竞技属 Eval 产品面（`apps.yaml` eval）；非机制内核；F1 `keep-observe`→relocate |
| 兼容 | `harness/arena` 薄 re-export shim |
| 生产 | CoreFacade `arena_*` → canonical |

**验收**：shim + canonical import；`DarwinArena` 经 `core.apps.eval.arena`；facade 冒烟可 import。

## 2. 非本切片

- `practice/`（Loop 录制，另立 keep-observe/迁出）  
- `decision_shadow/`  
- Arena HTTP 产品化 / 盲评 pack 改造  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
