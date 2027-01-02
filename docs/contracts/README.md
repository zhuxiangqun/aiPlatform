---
doc_type: Index
doc_id: CONTRACTS_INDEX
status: active
authority: index
purpose: 跨仓契约阅读入口
owner: 朱向群
version: 1.0
last_reviewed: 2026-11-15
---

# FDE / FDA / Org L5 契约索引（阅读顺序与维护责任）

本目录存放 FDE 工作台演进与 **Org L5（组织级单线闭环）** 的跨仓契约与评审产物。Core 运行时契约仍在 `aiPlat-core/docs/contracts/`。Ontology 契约正文在 [`knowledge/`](./knowledge/)（根路径 `ONTOLOGY_*` 仅留 stub）。五产品叙事契约在 [`products/five-products/`](./products/five-products/)（旧 `reports/five-products/contracts/` 仅留 stub）。

**A2 D4 离线契约快照**（路由库存等，不进图谱）：[`snapshots/`](./snapshots/)。
**A2 D3/CAP-5 能力主数据**（机读 YAML + join_map，不进图谱）：[`../capabilities/`](../capabilities/)。

> **本页职责拆分**
> - **阅读顺序**（下表）：接手/评审时读哪些契约文件。
> - **阶段 / 签收状态**（下文子弹列表）：以各契约正文、签收包与代码行为为准；本 README 的状态句会过期，**不以本页子弹为验收证据**。
> - 操作手册与 UI 真相见 `manuals/` / `pageManifest`，不在本索引重复维护。

**总原则：先方案后改码。**
- FDE Phase 0 已于 **2026-09-14** 宣布开工（见 [开工清单 v1](./FDE_PHASE0_KICKOFF_CHECKLIST.md) / [决策记录 v1](./FDE_DECISION_RECORD.md)）。
- Org L5 **P0–P4 已接线**（含 Fleet 门禁与 [`ORG_L5_RUNBOOK.md`](./ORG_L5_RUNBOOK.md)；**未**开生产 live IO）。
- **Phase C C0–C5 签收包就绪**，**C1.5 Interface YAML 已落地**（[`ORG_CHANNEL_INTERFACE_CHARTER.md`](./ORG_CHANNEL_INTERFACE_CHARTER.md)、[`ORG_M4_SIGNOFF_PACK.md`](./ORG_M4_SIGNOFF_PACK.md)）；**未**做 M4 客户签收。
- **K 波 K0–K5 已落地**，**F2 直写已拒绝**（令牌仅 `apply_proposal` / `rollback_proposal`；[`ORG_K_WAVE_CHARTER.md`](./ORG_K_WAVE_CHARTER.md)）。不称出错已变成规则；不替代 M4。
- **V 波 V0–V5 已落地**（[`ORG_V_WAVE_CHARTER.md`](./ORG_V_WAVE_CHARTER.md)）。不是 M4，也不是 L5。
- **E 波 E0–E2 已落地**（[`ORG_EDGE_ROLLBACK_CHARTER.md`](./ORG_EDGE_ROLLBACK_CHARTER.md)）。只撤回带快照的 merge 边。不是 M4。
- **H 波 H0–H5 已落地**（[`ORG_H_WAVE_CHARTER.md`](./ORG_H_WAVE_CHARTER.md)）。H4 沙箱开关开、live 拒。H5 人批才登记。不是 M4。

---

## 0. Org L5（组织级 / 企业大脑单线）— 推荐阅读顺序

| 顺序 | 文档 | 读什么 |
|:----:|------|--------|
| 1 | [`ORG_L5_CHARTER.md`](./ORG_L5_CHARTER.md) | L5 验收定义、非目标、阶段、话术 |
| 2 | [`ORG_L5_PILOT_SPEC.md`](./ORG_L5_PILOT_SPEC.md) | it-ops 试点故事、状态机、KPI、API 草图 |
| 3 | [`ORG_L5_DECISION_RECORD.md`](./ORG_L5_DECISION_RECORD.md) | D1–D5；**§5 D6–D10**；**§7 D-V**；**§8 D-E**；**§9 D-H** |
| 4 | [`ORG_CHANNEL_INTERFACE_CHARTER.md`](./ORG_CHANNEL_INTERFACE_CHARTER.md) | **Phase C**：渠道入站 / Interface / 岗位 / 用量 |
| 5 | [`ORG_M4_SIGNOFF_PACK.md`](./ORG_M4_SIGNOFF_PACK.md) | **C5 签收包**；≠ 客户已签字（**留存义务 · 不删**） |
| 6 | [`ORG_K_WAVE_CHARTER.md`](./ORG_K_WAVE_CHARTER.md) | **K 波 K0–K5**；不称规则已自动固化 |
| 7 | [`ORG_V_WAVE_CHARTER.md`](./ORG_V_WAVE_CHARTER.md) | **V 波 V0–V5**。不称 M4/L5 |
| 8 | [`ORG_EDGE_ROLLBACK_CHARTER.md`](./ORG_EDGE_ROLLBACK_CHARTER.md) | **E 波 E2**。带快照的 merge 边可撤回 |
| 9 | [`ORG_H_WAVE_CHARTER.md`](./ORG_H_WAVE_CHARTER.md) | **H 波 H0–H5**。H4 沙箱开、live 拒；H5 人批才登记 |
| 10 | [`ORG_S_WAVE_CHARTER.md`](./ORG_S_WAVE_CHARTER.md) | **S 波**商业短板；不称 M4 |

> Phase 0 开工勾选（已宣布）见 **§3.1**，不占主阅读顺序。

**注意**：本文 L5 ≠ 工厂 `release_engine` L5；≠ Action 阶梯 P2-L5 命名。

**操作手册入口（UI 真相）**：侧边栏以 `pageManifest` 为准——组织试点 `/org/pilot`、业务本体 `/knowledge/business`、知识库 `/knowledge/library`、应用工厂 `/app/factory`。合册索引见 [`../guides/README.md`](../guides/README.md)；FDE 导航见 [`../guides/fde/README.md`](../guides/fde/README.md)。

---

## 1. FDE 推荐阅读顺序（接手 / 评审）

| 顺序 | 文档 | 读什么 |
|:----:|------|--------|
| 1 | [`../architecture/plans/fde-workbench-evolution-plan.md`](../architecture/plans/fde-workbench-evolution-plan.md) | 方向、阶段、风险、非目标 |
| 2 | [`FDE_WORKBENCH_CONTRACT.md`](./FDE_WORKBENCH_CONTRACT.md) | 控制台边界、两类 Action、否定清单、**路径事实** |
| 3 | [`FDE_GUARD_REGISTRY_LANDING.md`](./FDE_GUARD_REGISTRY_LANDING.md) | 接到现有 guard/Registry/Store；**§2.0 路径修正** |
| 4 | [`audit_schema.v1.yaml`](../../aiPlat-core/core/harness/schemas/audit_schema.v1.yaml) | 审计字段、Eval 门、变更面白名单 |
| 5 | [`FDE_DECISION_RECORD.md`](./FDE_DECISION_RECORD.md) | 六问、假设、依赖、生效门禁 |
| 6 | [`FDE_WORKBENCH_GUARD_AND_AUDIT_MAPPING.md`](./FDE_WORKBENCH_GUARD_AND_AUDIT_MAPPING.md) | Phase 0/1 实施设计骨架 |
| 7 | [`FDE_PHASE5_CUSTOMER_ONBOARDING.md`](./FDE_PHASE5_CUSTOMER_ONBOARDING.md) | **现行**新客户接入操作清单（配置驱动） |
| 8 | [`FDE_ESCORT_EXIT_CHECKLIST.md`](./FDE_ESCORT_EXIT_CHECKLIST.md) | **现行**护航退出条件清单 |

> 开工勾选 / 扫描 / 烟测过程纸见 **§3.1**（路径仍在本目录；D4 已移出主阅读顺序）。

---

## 2. 依赖关系（简图）

```
演进方案 v1.1+
    ├── Workbench Contract ──┐
    ├── audit_schema.v1      ├──→ 决策记录（六问 + 六件套门禁）
    ├── Guard Landing        │         │
    ├── domain_literals_scan ┘         ▼
    └── action_branch_scan  ──→  Phase 0 开工清单 §E 签字
                                         │
                                         ▼
                              Guard/Audit Mapping（实施顺序）

Org L5（并行）
    Charter → Pilot Spec → Decision D1–D5 → Kickoff §E
         │
         ├──→ Phase 1…P4：connector fetch → OrgRun → Fleet/Runbook
         └──→ Phase C：Channel/Interface Charter（D6–D10）→ C1 Interface → C2 飞书入站
              M4 客户真线独立跟踪
```

---

## 3. 文件一览与责任分型（D4 · 2026-10-23）

> 本批 **0 迁 archive、0 删除**。能指认：**约束 / 现行操作 / 过程留存 / 签收**。

### 3.0 约束正文 / Charter / 现行操作

| 文件 | 状态 | 建议维护人 |
|------|------|------------|
| **`ORG_L5_CHARTER.md`** | **v1.5 · P0–P4** | 架构 |
| **`ORG_L5_PILOT_SPEC.md`** | **v1.0 · 规格冻结** | 架构 / 试点 Owner |
| **`ORG_L5_DECISION_RECORD.md`** | **v1.4 · D1–D10 + D-V + D-E + D-H** | **记录人**（每周） |
| **`ORG_CHANNEL_INTERFACE_CHARTER.md`** | **v1.5 · C5 签收包就绪** | 架构 / Org Owner |
| **`ORG_K_WAVE_CHARTER.md`** | **v1.6 · K5 落地；F2 直写已拒绝** | 架构 / Org Owner |
| **`ORG_V_WAVE_CHARTER.md`** | **v1.0 · V0–V5 已落地；不称 M4** | 架构 / Org Owner |
| **`ORG_EDGE_ROLLBACK_CHARTER.md`** | **v1.0 · E2 已落地；不称 M4** | 架构 / Org Owner |
| **`ORG_H_WAVE_CHARTER.md`** | **v1.0 · H0–H5 已落地** | 架构 / Org Owner |
| **`ORG_S_WAVE_CHARTER.md`** | **v1.0 · S 波** | 架构 / Org Owner |
| **`ORG_L5_RUNBOOK.md`** | **现场运行** | 试点 Owner |
| 演进方案 | v1.1+ 待评 | 架构 |
| `FDE_WORKBENCH_CONTRACT.md` | 待评 | 架构 |
| `FDE_GUARD_REGISTRY_LANDING.md` | v1.1 待评 | 架构 / 平台 |
| `audit_schema.v1.yaml` | 语义冻结待评 | 平台 / harness |
| `FDE_DECISION_RECORD.md` | v0.3 填写中 | **记录人**（§6 每周） |
| `FDE_WORKBENCH_GUARD_AND_AUDIT_MAPPING.md` | v0.2 设计 | 平台 |
| `FDE_PHASE5_CUSTOMER_ONBOARDING.md` | **现行操作** | 交付 / FDE |
| `FDE_ESCORT_EXIT_CHECKLIST.md` | **现行操作** | 交付 / FDE |
| `FDE_USAGE_SIGNAL_MINIMAL_SET.md` | 用量信号约束（代码引用） | 平台 |

### 3.1 过程留存（路径保留 · 阅读降权 · C3+D4）

> 仍在 `docs/contracts/`（**未迁 archive、未删**）：有契约/代码/手册入链或开工证据价值。
> **不计入** §0–§1 推荐阅读主路径；验收不以本表状态句为准。

| 文件 | 责任分型 | 建议维护人 |
|------|----------|------------|
| `domain_literals_scan.md` | 扫描过程纸 | 记录人 + 复核 |
| `action_branch_scan.md` | 扫描过程纸 | 记录人 + 复核 |
| `audit_mapping_report.md` | 扫描产物（可再生） | 平台 |
| `FDE_PHASE1_HITL_SMOKE.md` | 烟测过程纸 | 检查人 |
| `FDE_PHASE0_KICKOFF_CHECKLIST.md` | 开工勾选（已宣布；留存证据） | 检查人 / 复核人 |
| `ORG_L5_PHASE0_KICKOFF_CHECKLIST.md` | 开工勾选（已宣布；留存证据） | 检查人 / 复核人 |

### 3.2 签收包（留存义务 · 默认不删）

| 文件 | 说明 |
|------|------|
| `ORG_M4_SIGNOFF_PACK.md` | C5 签收包就绪 ≠ 客户已签字；**Q2 有留存义务** |

---

## 4. 评审周三件事（纪律）

### FDE

1. **路径修正**（清单 §B）— 不做则守卫扫空
2. **六问 Owner + Deadline**（决策记录）— 不做则决策悬空
3. **六件套 + 开工清单 §E** — 缺一不可，否则不开工

### Org L5

1. **五问 D1–D5 书面确认** — 不做则 Pilot 漂移
2. **Kickoff §E** — 缺一不可，否则不准 Phase 1 改码
3. **话术**：未达 M4 不称全域企业大脑 / OpenAI L5 已达成

---

## 5. 路径速查

| 层 | 路径 |
|----|------|
| 前端工作台 | `aiPlat-management/frontend/src/pages/Diagnostics/` |
| 后端 FDE | `aiPlat-platform/apps/fde/` |
| API | `/api/platform/apps/fde` |
| Org（规划） | `aiPlat-platform/apps/org/`（D4 确认后） |
| 守卫引擎 | `scripts/architecture_guard.py` + `arch_guard_rules*` |

**MUST**：FDE 工作台改动的 PR 勾选 `FDE_WORKBENCH_CONTRACT.md` §4/§7。
**MUST**：Org L5 改码 PR 勾选 `ORG_L5_CHARTER.md` §3 否定清单 + Kickoff 已宣布 Phase。
