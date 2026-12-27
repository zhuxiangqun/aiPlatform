---
doc_type: Index
doc_id: ARCH_PLANS_INDEX
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: architecture/plans 目录导航；标明全体非现状
scope_in: 规划/草案/评审材料索引
scope_out: 跨层契约正文、As-Is 实现状态
owner: 朱向群
version: 1.1
review_cycle: on-change
---

# 架构规划（`plans/`）

> **非现状。** 本目录描述目标边界、落地方案、评审材料与执行草案（DOCUMENT_SYSTEM §十一 `keep`）。  
> **不得**当作当前仓库已实现的架构说明书。

## 读现状请去

1. [`../system-architecture-contract.md`](../system-architecture-contract.md) — 跨层 canonical  
2. [`../core/core-layer1-latest.md`](../core/core-layer1-latest.md) — Layer 1 指针  
3. [`../../../aiPlat-core/docs/ARCHITECTURE_STATUS.md`](../../../aiPlat-core/docs/ARCHITECTURE_STATUS.md) — 实现状态（须证据）  
4. [`../README.md`](../README.md)「产品能力面读序」— Pi / 评测 / 知识 / 进化 / FDE / 外源  
5. [`../../reference/glossary.md`](../../reference/glossary.md) — **全工作区术语 SSOT**

## Harness × 媒体垂直包（2026-12-26）

| 类型 | 文档 |
|------|------|
| 立约 + 债务表 + 拆包（设计权威） | [`harness-media-pack-decouple.md`](./harness-media-pack-decouple.md) |
| 债务 ratchet 探针 | `scripts/check_harness_media_pack_debt.py` |

> 裁决：**Path0 媒体不算 harness 合法垂直内核**；包厚引擎瘦。

## Agent Harness 选型 / 发布输入 / P0-G（2026-12-23 Phase 0）

| 类型 | 文档 |
|------|------|
| 选型手册（工程 SSOT） | [`agent-harness-placement-manual.md`](./agent-harness-placement-manual.md) |
| V/S ↔ 评测 Phase D 对照 | [`harness-release-input-vs-eval-phase-d.md`](./harness-release-input-vs-eval-phase-d.md) |
| P0-G A3 红线草案 | [`p0g-a3-redline-rules-draft.md`](./p0g-a3-redline-rules-draft.md) |
| P0-G G2 签批可信源设计 | [`p0g-a3-approval-trust-design.md`](./p0g-a3-approval-trust-design.md) |
| AGENTS 短片段 | [`agent-harness-agents-snippet.md`](./agent-harness-agents-snippet.md) |

## Harness×infra×Managed Agents（现行）

| 类型 | 文档 |
|------|------|
| 规划正文（draft v1.6） | [`harness-os-infra-managed-agents.md`](./harness-os-infra-managed-agents.md) |
| A0 独立评审纪要（签字） | [`harness-os-infra-managed-agents-a0-review.md`](./harness-os-infra-managed-agents-a0-review.md) |
| M2 / A0-6 CAPABILITIES 双签 | [`harness-os-infra-m2-a06-capabilities-review.md`](./harness-os-infra-m2-a06-capabilities-review.md) |
| Phase A 盘点（门 1） | [`harness-os-infra-phase-a-inventory.md`](./harness-os-infra-phase-a-inventory.md) |
| Phase A 决议（门 2 · 已批准） | [`harness-os-infra-phase-a-resolution.md`](./harness-os-infra-phase-a-resolution.md) |
| F1 allowlist + 季起算 | [`harness-os-infra-phase-f1-allowlist.md`](./harness-os-infra-phase-f1-allowlist.md) + [`harness-f1-allowlist.yaml`](./harness-f1-allowlist.yaml) |
| D-vault 估工 | [`harness-os-infra-phase-d-vault-estimate.md`](./harness-os-infra-phase-d-vault-estimate.md) |
| F5 keep-observe 笔记 | [`harness-os-infra-phase-f5-keep-observe-notes.md`](./harness-os-infra-phase-f5-keep-observe-notes.md) |

**已结 min / F2 kickoff 收据（221）** 已迁出本目录，见  
[`docs/archive/harness-os-infra-kickoffs-2026-12/`](../../archive/harness-os-infra-kickoffs-2026-12/README.md)。  
changelog 中的 `` `…-*-kickoff.md` `` 文件名仍作切片锚点，正文在归档目录。

## 能力资产生命周期（工厂 ∩ 单独生成）

| 类型 | 文档 |
|------|------|
| 修订终稿（P0–P5 已落地；设计权威仍非契约正文） | [`capability-asset-unified-lifecycle.md`](./capability-asset-unified-lifecycle.md) |
| 外源 COMPAT 真源 | [`external-asset-interop-compat-tiers.md`](./external-asset-interop-compat-tiers.md) |

## 本目录其它

| 类型 | 示例 |
|------|------|
| 现行交付摘要（仍非契约） | [`pi-thin-runtime.md`](./pi-thin-runtime.md) |
| 五产品 / 评测 / 演化等规划 | `ai-platform-five-products-*`、`eval-*`、`ollaya-*` 等 |
| 文档治理过程 | [`doc-cleanup-layers.md`](./doc-cleanup-layers.md)（L1–L6 已收口） |

过期过程稿见 [`docs/archive/`](../../archive/)。
