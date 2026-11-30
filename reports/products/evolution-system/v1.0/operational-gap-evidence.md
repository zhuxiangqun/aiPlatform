---
doc_type: Report
doc_id: EVO_SYS_V10_OPERATIONAL_GAP
status: measurement
authority: evidence
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: 进化系统 v1.0 Operational（EV12–EV14）初步盘点
---

# 进化系统 v1.0 — Operational 差距证据（测量）

> Operational / Extended 负向项；**不得**宣称 `operational_ready` / `certified`。

| ID | 状态 | 证据 | 缺口 |
|---|---|---|---|
| EV12 production_write / Canary | **partial** | `evolution_production_auth.py` 签发/撤销/断言；全局 Canary MUST `production_auth_id`（Neg-PW）；HTTP `…/production-auth` | 组织级授权审批流 / 安全会签强制未闭合 |
| EV13 AIS detect-only | **partial** | Neg-AIS + `ais_journal` 本地检测落盘；status `ais_journal` 摘要 | **仍非**生产事件总线；误报运营 KPI 未闭合 |
| EV14 第二宿主 | **partial** | `stub_host.py` 三端口可运行旅程 + 文档 stub；Neg-PL/Neg-PW 演示；**OD5=Stub-only** | **非**真实第二系统认证包；`ev14_certified` 恒 false |
| EV18 / EV19 | **见管理差距稿** | freeze + drills/ | → [management-gap-evidence.md](./management-gap-evidence.md) |

## 交叉验证

```bash
grep -n 'assert_production_write_authorized\|evo.production_write_denied' \
  aiPlat-core/core/apps/digital_human/service/evolution_production_auth.py \
  aiPlat-core/core/harness/evo_compute/canary_bridge.py
grep -n 'evo.ais_auto_repair_forbidden' aiPlat-core/core/harness/evo_compute/ais.py
grep -n 'run_stub_host_journey\|ev14_certified' \
  aiPlat-core/core/harness/evo_compute/stub_host.py
```

## 引用

- [host-adapter-example-stub.md](./host-adapter-example-stub.md)
- [management-gap-evidence.md](./management-gap-evidence.md)
