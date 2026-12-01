---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_177_KPIPE_SUITE_SPLIT_OBSERVE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-177——ledger-bound run_*_suite 拆分观察设计（不物理迁 FactLedger）
scope_in: 分类表 + 边界；声明仍 keep-observe
scope_out: 不迁 FactLedger 类；不迁 ledger-bound suite 代码
owner: 朱向群
version: 1.0
---

# Phase F2-177 启动纪要 — fact_ledger suite 拆分观察

> F2-175/176 已剥纯 gate/纯 vendor suite。剩余 suite 均触碰 FactLedger I/O。

## 1. 决议

| 项 | 决议 |
|----|------|
| 处置 | **观察设计**；包级仍 keep-observe |
| 物理迁出 | **无** |

## 2. 分类（2026-12-01 机读）

| 簇 | 代表 | 处置 |
|----|------|------|
| 已迁纯面 | gateway gates / eval gates / vendor matrix suite | apps/evaluation |
| Ledger I/O 套件 | `run_*_suite`（除 vendor matrix）、`ingest_datasource_raw`、`unified_query_gateway` | **留 harness** |
| 存储核 | `FactLedger` / `get_fact_ledger` | **留 harness** |

若未来要剥 suite：须先抽出「suite 编排」与「ledger 读写」接口，禁止整文件搬家。

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
