---
doc_type: Report
doc_id: EVO_SYS_V10_CORE_APPROVAL
status: active
authority: evidence
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: 实现侧 core_ready 批准记录；≠ 标准包 ADR；≠ certified；≠ E5
---
# 进化系统 v1.0 — Core 实现批准记录

> **性质**：实现侧 Core 批准（2026-11-28）。  
> **机读权威**：同目录 [`core-approval-record.json`](./core-approval-record.json) → `get_evo_core_approval_status()`。  
> **不是**：标准包 ADR（`approval-record-v1.0.approved.json`）。  
> **不是**：`certified`。**禁止**：`e5_claimed=true`。  
> **不是**：负向套件回执里的 `core_ready` 字段（该字段恒 false）。

## 0. 结论栏

| 字段 | 值 |
|---|---|
| `decision` | `core_ready_approved` |
| `core_ready` | **true** |
| `certified` | **false** |
| `e5_claimed` | **false** |
| `record_id` | `CORE-EVO-SYS-v1.0-20261128` |
| `approval_date` | 2026-11-28 |

## 1. 前置条件清单

### 1.1 RACI 真人签字

- [x] `raci-roster.yaml` 各行 `*_display` 已换成真人  
- [x] 每一行 Owner（朱向群）≠ Approver（朱莹）  
- [x] `signoff.filled=true`；Security 朱鸿林 + Product 朱向群（职责分离豁免由 Security 接受）  
- [x] 自检：`load_raci_roster()['core_ready_eligible'] is True`

### 1.2 Core 测量（EV01–EV07）

对照：`core-gap-evidence.md` / `extended-gap-evidence.md`（EV07）。

- [x] EV01 Genome Registry — 同意标 exists（附条件：跨宿主 Registry 未抽象）  
- [x] EV02 状态机 — 同意（附条件：台账为子集）  
- [x] EV03 三端口 — 同意（附条件：Stub ≠ 真实第二宿主；`ev14_certified=false`）  
- [x] EV04 Fitness 硬约束 — 同意  
- [x] EV05 HUMAN_GATE + 非 E5 — 同意  
- [x] EV06 血缘/预算/回滚 — 同意（附条件：跨宿主血缘产品面仍弱）  
- [x] EV07 holdout / `claim_eligible` — 同意（附条件：ACL/生产总线未闭合属 Extended）  

### 1.3 N.2.1 Core 负向套件

```bash
PYTHONPATH=aiPlat-core python3 -c \
  "from core.harness.evo_compute.negatives_suite import run_evo_system_negatives_suite as r; s=r(); print(s['passed'], s['total'], s['core_ready'])"
```

- [x] 套件全部 passed（**7 / 7**，2026-11-28 本地跑）  
- [x] 复核人知悉：回执里 `core_ready` 字段**恒 false**；绿 ≠ 本记录批准  
- [x] Neg-HG / Neg-PL / Neg-E5：见 `core/apps/evaluation/evo_compute_negatives_suite.py` + 上条复现命令  

### 1.4 诚实边界确认

- [x] 不宣称 E5  
- [x] 不宣称 `certified`  
- [x] 不宣称真实第二宿主 / 生产 AIS 总线已就绪  
- [x] EvolutionStatus / 程序切片完成 ≠ 本批准之充分条件（本批准另含 RACI+非作者复核）  

## 2. 证据包引用

| # | 路径 / 链接 | 说明 |
|---|---|---|
| 1 | `reports/products/evolution-system/v1.0/core-gap-evidence.md` | EV01–06 |
| 2 | `reports/products/evolution-system/v1.0/extended-gap-evidence.md` | EV07 等 |
| 3 | `reports/products/evolution-system/v1.0/raci-roster.yaml` | 已签 |
| 4 | `reports/products/evolution-system/v1.0/program-slices-status.md` | 切片盘点 |
| 5 | `reports/products/evolution-system/v1.0/reviewer-checklist.md` | |
| 6 | N.2.1 本地复现：`passed=7 total=7`（suite `core_ready` 仍 false） | 2026-11-28 |
| 7 | `docs/standards/evolution-system/v1.0/schemas/conformance/approval-record-v1.0.approved.json` | 标准包批准（引用，非本记录） |

## 3. 非作者复核人

| 角色 | 姓名 | 与作者关系 | 日期 | 结论 | 签名或工单 |
|---|---|---|---|---|---|
| Security（MUST） | 朱鸿林 | 非作者 | 2026-11-28 | 同意（附条件见下） | 按当事人指示录入 |
| Architecture（非作者，SHOULD） | 朱莹 | 非作者 | 2026-11-28 | 同意（附条件见下） | 按当事人指示录入 |
| Product（SHOULD） | 朱向群 | **作者兼任** | 2026-11-28 | 会签 | 职责分离豁免见 §4 |
| Data Governance（MAY） | — | — | — | 未单独会签本记录 | — |

附条件：

```text
1. EV03：真实第二宿主仍缺；不得宣称 EV14 certified / 「已支持任意系统」。
2. EV13：仅有 ais_journal + Neg-AIS；不得宣称生产 AIS 事件总线就绪。
3. certified / E5 仍禁止；套件回执 core_ready 字段保持恒 false，以本文件为宣称依据。
4. Product 由作者朱向群兼任，须维持 Security 非作者批准有效。
```

否决理由：

```text
（无）
```

## 4. 作者披露

| 字段 | 值 |
|---|---|
| 实现/证据作者 | 朱向群 |
| 是否同时任 Architecture/Product | Product 会签兼任；本记录 Architecture 复核人为朱莹（非作者） |
| 职责分离豁免 | `accepted_by: Security 朱鸿林`；作者不得作为唯一批准人（Security+Architecture 非作者已签） |

## 5. 最终声明

```text
decision=core_ready_approved 仅表示：
  实现侧 Core（EV01–EV07 + N.2.1 + 已签字 RACI）经非作者（Security 朱鸿林、Architecture 朱莹）复核通过。
本记录不表示：
  certified、E5、生产 AIS 总线、真实第二宿主、对外增益 claim 自动成立。
```
