---
doc_type: Report
doc_id: EVO_SYS_V10_EXTENDED_GAP
status: measurement
authority: evidence
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: 进化系统 v1.0 Extended（EV07–EV17 / EV12–13）测量
---

# 进化系统 v1.0 — Extended 差距证据（测量）

> `partial` ≠ `extended_ready` / `certified`。  
> 程序切片已接线；**不得**仅凭本表宣称 exists 全满。

| ID | 状态 | 证据 | 缺口 |
|---|---|---|---|
| EV07 holdout | **partial→偏 exists** | `resolve_claim_eligible`；dataset+significant 才可 claim；Neg-PL | ACL/审计/版本冻结未按标准闭合 |
| EV08 DE/ES | **partial** | `run_de_es_offline` + Facade Neg-UM 默认 | 符合性检查表签字 |
| EV09 GA | **partial→偏 exists** | `run_ga_offline` 支持 int+enum；样例 JSON；lineage 落盘 | 非数值 enum / GP 仍非目标 |
| EV10 域表+仪表≠基因 | **partial** | 域表文档 + EvolutionStatus 话术 | 程序 `D.*` 全量登记 UI |
| EV15 domain_id | **partial→偏 exists** | 三试点 `D.*`；缺 domain_id → `warnings`（不阻断） | 强制 MUST 尚未对非试点开启 |
| EV16 实验+预算 | **partial** | jsonl 实验台账 + 搜索绑定 | 默认 harness 仍 opt-in |
| EV17 HG 队列运营 | **partial** | 账龄/拒绝原因/RACI | 真人签字 + SLA KPI |
| EV12 生产写授权 | **partial** | `evolution_production_auth` + Canary Neg-PW | 组织审批流 |
| EV13 AIS | **partial** | Neg-AIS + ais_journal | 生产事件总线仍缺 |
| EV11 唯一门面 | **partial** | CoreFacade + digital_human router | 并行入口表仍须文档闭合 |

## 负向套件

```bash
PYTHONPATH=aiPlat-core python3 -c \
  "from core.harness.evo_compute.negatives_suite import run_evo_system_negatives_suite as r; print(r()['passed'], r()['total'], r()['core_ready'])"
```

## 引用

- [operational-gap-evidence.md](./operational-gap-evidence.md)
- [management-gap-evidence.md](./management-gap-evidence.md)
