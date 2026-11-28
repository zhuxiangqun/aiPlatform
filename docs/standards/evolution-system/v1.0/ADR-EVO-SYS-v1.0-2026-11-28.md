---
doc_type: Standard
status: active
authority: supporting
doc_id: ADR_EVO_SYS_V10_2026_11_28
last_reviewed: 2026-11-28
purpose: 批准进化系统标准包 v1.0
---
# ADR-EVO-SYS-v1.0-2026-11-28：批准进化系统标准 v1.0

## 状态

Accepted

## 日期

- 起草日期：2026-11-28
- 批准日期：2026-11-28
- 生效日期：2026-12-12（批准后 ≥14 日）

## 背景

aiPlat 已具备 `evo_compute` 底座、三试点 Genome、HUMAN_GATE 台账与生命体健康仪表。  
需要与知识体系 v4.3.1 同构的标准包，把「生命体 / **系统进化域（全系统 `D.*`，不限于顾问七目标切片）** / 基因 / **进化管理（实验·预算·人批·冻结）** / 协处理器 / 非 E5」写成可认证契约，并明确可抽成**辅助任意宿主**的独立进化内核边界。  
草案经批准前最小修复与复核后，达到可批准质量。

## 决定

1. 批准 `docs/standards/evolution-system/v1.0/` 为进化系统标准 v1.0；自 **2026-12-12** 起生效；  
2. 新进化能力 MUST 符合本标准附录；禁止第二套并行「自优化」语义；  
3. **标准批准 ≠ 实现 certified**；`e5_claimed` / `certified` / `production_write` 默认 false；`core_ready` 另按附录 N；  
4. 既有 `aiplat-evolutionary-computation-architecture.md` / `aiplat-evolution-implementation-plan.md` 降为 **supporting**，冲突以本标准为准；  
5. 作者披露与职责分离豁免适用（同 KS v4.3.1：Security / Data Governance 须非作者）；  
6. 实施计划另批程序 MUST 含：**将 EvolutionStatus 演进为人批 + 实验运营面**（见 `evolution-system-v1.0-implementation-plan.md` §1.1）。

## 批准人

| 角色 | 姓名 | 状态 |
|---|---|---|
| Architecture Review | 朱向群（作者） | approved |
| Security | 朱鸿林（非作者） | approved |
| Data Governance | 朱莹（非作者） | approved |
| Product | 朱向群（作者） | approved |

## 记录

- 批准记录：`schemas/conformance/approval-record-v1.0.approved.json`
- 待批留痕：`schemas/conformance/approval-record-v1.0.pending.json`（历史）
- Schema 清单：`schemas/manifest-v1.0.json`（`status: approved`）
- 实施计划：`docs/architecture/plans/evolution-system-v1.0-implementation-plan.md`
- 评审清单：`reports/products/evolution-system/v1.0/reviewer-checklist.md`
- 诚实边界：标准批准 ≠ `core_ready` ≠ `certified` ≠ 程序已按标准改造
