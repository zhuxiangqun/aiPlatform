---
doc_type: Index
doc_id: README_26EE0B
last_reviewed: 2026-12-04
status: active
authority: supporting
---
# 架构文档导航

## 架构读序（先整机，再契约，再规划）

| 顺序 | 文档 | 角色 |
|:---:|------|------|
| 0 | [overview.md](overview.md)#1-完整系统架构图一眼看懂 | **整机一张图**（Mermaid）+ 全景说明（supporting） |
| 1 | [system-architecture-contract.md](system-architecture-contract.md) | **跨层 canonical**（依赖方向、身份透传、clause-sync） |
| 2 | [boundary-standard.md](boundary-standard.md) | 层边界判定 |
| 3 | [core/core-layer1-latest.md](core/core-layer1-latest.md) → `aiPlat-core/docs/` | Layer 1 指针；实现状态见 STATUS / contracts |
| 4 | [execution-decision-matrix.md](execution-decision-matrix.md) 等 | Living Spec（冲突以 0–2 + 代码为准） |
| 5 | [plans/](plans/) | **非现状**规划（见 [`plans/README.md`](plans/README.md)） |

> 代码优先。勿把 `plans/` 或白皮书评分当成当前实现说明书。

## 运行时两刀（OS · 进化）— 主架构曾易漏

| 主题 | As-Is / 证据 | 标准或规划 | 诚实边界 |
|------|----------------|------------|----------|
| **Harness ≈ AI OS** | [`ARCHITECTURE_STATUS.md`](../../aiPlat-core/docs/ARCHITECTURE_STATUS.md) Q1–Q7 + **残差冻结** | [`plans/harness-os-infra-managed-agents.md`](plans/harness-os-infra-managed-agents.md) | 规划 ≠ 全部达标；无解冻条件禁同构 kickoff |
| **遗传进化 / Genome** | `evo_compute` + `digital_human/evolution_*` + EvolutionStatus | [`standards/evolution-system/v1.0/`](../standards/evolution-system/v1.0/README.md) | ADR Accepted ≠ certified / E5；`production_eval_bridged` 仍 false（CHANGELOG `+freeze1`） |

合成叙事与读序见 [overview.md §1–§3](overview.md)。

## 产品能力面读序（与「四层平台」互补）

> 平台契约讲 **层怎么叠**；本节讲 **产品/能力怎么切**。总索引：[`docs/products/five-products/README.md`](../products/five-products/README.md)。  
> `plans/` 里同名大稿仍是 **非现状**；下表「优先入口」以模块定义 / 指南 / 标准包 / 现行包 README 为准。

| 能力 | 优先入口（As-Is / 定义） | 补充 |
|------|-------------------------|------|
| **Pi** | [`packages/aiplat-pi-runtime/README.md`](../../packages/aiplat-pi-runtime/README.md) · [`products/.../modules/pi/MODULE.md`](../products/five-products/modules/pi/MODULE.md) | living 摘要 [`plans/pi-thin-runtime.md`](plans/pi-thin-runtime.md)（≠ Enterprise Runtime） |
| **评测** | [`products/.../modules/evaluation/README.md`](../products/five-products/modules/evaluation/README.md) | 协议 [`EVAL_PROTOCOL.md`](../products/five-products/modules/evaluation/EVAL_PROTOCOL.md)；`plans/eval-*` 为规划 |
| **知识** | [`guides/knowledge/knowledge-system.md`](../guides/knowledge/knowledge-system.md) · 标准 [`standards/knowledge-system/v4.3.1/`](../standards/knowledge-system/v4.3.1/) | 本体模块 [`modules/ontology/MODULE.md`](../products/five-products/modules/ontology/MODULE.md) |
| **进化** | [`standards/evolution-system/v1.0/README.md`](../standards/evolution-system/v1.0/README.md) | **≠ certified**；实现 `evo_compute` / digital_human；运营面 EvolutionStatus；停刀见 CHANGELOG `+freeze1` |
| **Harness-OS** | [`ARCHITECTURE_STATUS.md`](../../aiPlat-core/docs/ARCHITECTURE_STATUS.md) | 规划 [`harness-os-infra-managed-agents.md`](plans/harness-os-infra-managed-agents.md)（非现状） |
| **FDE** | [`guides/fde/`](../guides/fde/) · [`modules/fde/MODULE.md`](../products/five-products/modules/fde/MODULE.md) | 交付操作手册 + 产品边界 |
| **外源 / 诊断互操作** | [`modules/diagnosis/MODULE.md`](../products/five-products/modules/diagnosis/MODULE.md) · 叙事契约 [`contracts/products/five-products/`](../contracts/products/five-products/) | 落地方案见 [`plans/external-interop-v1.0-implementation-plan.md`](plans/external-interop-v1.0-implementation-plan.md)（非现状） |
| **平台控制面（aiPlat）** | [`modules/aiplat/MODULE.md`](../products/five-products/modules/aiplat/MODULE.md) | 与四层契约交叉；控制面细节见 MODULE / CONTROL_PLANE |

## 核心参考（当前状态）

| 文档 | 说明 |
|------|------|
| [system-architecture-contract.md](system-architecture-contract.md) | **跨层契约（canonical）** |
| [boundary-standard.md](boundary-standard.md) | 层边界判定标准 |
| [overview.md](overview.md) | **整机全景**（四层 × OS × 进化 × 能力面；supporting；非规范正文） |
| [execution-decision-matrix.md](execution-decision-matrix.md) | **执行决策矩阵（Living Spec）**：按场景选用程序/LLM/Skill/Agent/流水线；三层架构人话说明；代码证据见文末附录 |
| [execution-path-acceptance-checklist.md](execution-path-acceptance-checklist.md) | **执行路径验收清单**：`apps.yaml` × 代表 API × 厚/薄/程序可勾选；与决策矩阵互补（矩阵讲选型，清单讲入口对错） |
| [execution-quality-gates.md](execution-quality-gates.md) | 执行产物质量门禁 + 结果展示：`output_schema` / `x-display-profile` 驱动统一渲染（非按 Agent 复制 UI；与决策矩阵互补） |
| [capability-profile.md](capability-profile.md) | 能力剖面等级与注入表（决策矩阵层 C） |
| [core/core-layer1-latest.md](core/core-layer1-latest.md) | Layer 1 **导航指针**（正文在 `aiPlat-core/docs/`；含实现一致性抽检） |
| [plans/README.md](plans/README.md) | 规划目录索引（**全体非现状**） |
| [plans/doc-cleanup-layers.md](plans/doc-cleanup-layers.md) | 全仓文档瘦身分层计划（L1–L6 ✅ 2026-11-30） |
| [governance.md](governance.md) | 治理文档 |
| [enterprise_deployment.md](enterprise_deployment.md) | 企业部署选型：AI 网关两层五类 × 选型三问 / 失效模式 |
| [private-control-plane.md](private-control-plane.md) | PolicyGate / ApprovalGate 权威短入口 |
| [../knowledge-system.md](../guides/knowledge/knowledge-system.md) | 知识系统完整指南：向量KB/GraphIndex/Wiki/本体/检索/运维 |
| [slo.md](slo.md) | SLO 定义 |

## 当前交付：Pi Thin Runtime

| 文档 | 说明 |
|------|------|
| [plans/pi-thin-runtime.md](plans/pi-thin-runtime.md) | Pi 产品定位与轴 A/B living 摘要（Thin；≠ 五产品 Enterprise Runtime） |
| [../../packages/aiplat-pi-runtime/README.md](../../packages/aiplat-pi-runtime/README.md) | 包入口、Pi-only 与企业可选回连 |

## ADR 裁决

| 文档 | 说明 |
|------|------|
| [evaluator_calibration.md](../decisions/architecture/evaluator_calibration.md) | 评估器校准（ADR） |
| [tot_reserve.md](../decisions/architecture/tot_reserve.md) | ToT 保留决策（ADR） |
| [ADR-EVAL-CAPABILITY-CASE-PACK-V1.md](../decisions/architecture/ADR-EVAL-CAPABILITY-CASE-PACK-V1.md) | Eval Case Pack ADR |

## 规划与路线图（非现状）

> 下列文档描述目标边界或执行草案，**不代表**当前仓库已拆成五服务或已交付完整 Enterprise Runtime。  
> 目录级说明见 [`plans/README.md`](plans/README.md)。现行 Pi 见上方「当前交付」。

| 文档 | 说明 |
|------|------|
| [五产品 Decision Brief](plans/ai-platform-five-products-decision-brief.md) | 评审会摘要：批准范围、非目标、5 项当场决策和 Gate |
| [plans/](plans/) | 其他规划（优化路线图、FDE 演进、DR 等）；过期过程稿见 `docs/archive/plans-*`（C3） |
| [五产品目标架构与 ADR 母稿](plans/ai-platform-five-products-target-architecture.md) | aiPlat / Pi / 本体 / FDE / 诊断的产品边界、数据 owner、共享契约与部署拆分原则 |
| [五产品评审与首个纵向切片执行计划](plans/ai-platform-five-products-execution-plan.md) | 现状盘点、契约、兼容矩阵、MVP 范围、决策门与端到端验收计划 |

## 合规

| 文档 | 说明 |
|------|------|
| [eu-ai-act-compliance.md](eu-ai-act-compliance.md) | EU AI Act 合规评估 |
