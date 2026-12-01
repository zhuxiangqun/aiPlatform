---
doc_type: Index
doc_id: CORE_LAYER1_LATEST_F283AF
last_reviewed: 2026-11-30
status: active
authority: index
purpose: 根 docs 对 Layer 1 的导航指针；禁止在此复述 core 实现细节
scope_in: 权威路径指引、文档归属、2026-11-30 实现一致性抽检结论
scope_out: Harness/Agent/Skill/MCP 详述、跨层 MUST 规范正文、能力清单
owner: 朱向群
version: 2.0
review_cycle: on-change
---

# Layer 1（aiPlat-core）文档入口

> **本文件不再承载「最新架构详述」。** 根 `docs/` 只放跨层契约与索引；Layer 1 正文在子仓（见 `DOCUMENT_SYSTEM.md` §3.4）。

## 1. 读哪里（权威顺序）

| 用途 | 权威路径 | authority |
| ------ | ---------- | ----------- |
| 跨层边界 / 依赖 / 身份透传 | [`docs/architecture/system-architecture-contract.md`](../system-architecture-contract.md) | canonical |
| Core **运行时**行为契约 | [`aiPlat-core/docs/contracts/01-architecture-contract.md`](../../../aiPlat-core/docs/contracts/01-architecture-contract.md) | canonical |
| Core 文档导航 + 概念入口 | [`aiPlat-core/docs/index.md`](../../../aiPlat-core/docs/index.md) | index |
| 子系统实现状态（须带证据） | [`aiPlat-core/docs/ARCHITECTURE_STATUS.md`](../../../aiPlat-core/docs/ARCHITECTURE_STATUS.md)（含 11-15→11-30 增量） | reference |
| 文档保真度全表 | [`aiPlat-core/docs/DOC_FIDELITY_AUDIT_2026-11-30.md`](../../../aiPlat-core/docs/DOC_FIDELITY_AUDIT_2026-11-30.md) | reference |
| Harness 分册 | [`aiPlat-core/docs/harness/`](../../../aiPlat-core/docs/harness/)（根侧摘要：[`docs/reference/harness/`](../../reference/harness/)） | supporting |
| 能力是否已实现 | 根 [`AIPLAT_CAPABILITIES.md`](../../../AIPLAT_CAPABILITIES.md) | SoT |

配图（历史示意，非 SSOT）：[`core-layer1-architecture.png`](../assets/core-layer1-architecture.png)、[`core-layer1-execution.png`](../assets/core-layer1-execution.png) — 生成于 2026-11-03，仅作示意。

## 2. 为何不合并进根 docs

- 子仓 `aiPlat-core/docs/` 由 Layer 1 owner 维护；根 docs **不复制**层内正文。
- 硬合并会制造第二份叙事，违反「同一内容唯一归属」。
- 根侧只保留本指针 + 跨层 contract。

## 3. 实现一致性抽检（2026-11-30，As-Is）

规则：代码优先。全文保真度底账见 [`DOC_FIDELITY_AUDIT_2026-11-30.md`](../../../aiPlat-core/docs/DOC_FIDELITY_AUDIT_2026-11-30.md)（74 篇分级 + P0/P1 已处置）。

### 3.1 仍大体对齐

| 主题 | 证据 |
| ------ | ------ |
| Agent/Skill Managers + workspace reserved_ids | `core/management/agent_manager.py`、`skill_manager.py` |
| Harness Loop 主路径（ReAct / PlanExecute） | `ARCHITECTURE_STATUS` 决策 2 + `harness/execution/loop/`；`architecture/index.md` As-Is 表述正确 |
| CoreFacade 为 platform→core 门面 | `core/api/core_facade.py`（大量 re-export）；contracts 多处 clause-sync |
| PolicyGate | `harness/infrastructure/gates/policy_gate.py` |
| `apps/` 业务模块布局 | `core/apps/{fde,eval,digital_human,…}`；digital_human 实现在 `apps/digital_human/service/`（harness 仅 BOUNDARY/XIAOZHU） |

### 3.2 文档漂移 / 不准（须修或降权）

| 问题 | 位置 | 现码事实 |
| ------ | ------ | ---------- |
| ~~根「最新架构详述」~~ | 本文件旧正文（至 2026-11-15） | 已改为指针；旧 Mermaid/流程勿再当 SSOT |
| `engine/.../mcps` 写死为存在目录 | `aiPlat-core/docs/index.md` Engine vs Workspace | 代码默认路径是 `core/engine/mcps`（`MCPManager._resolve_mcp_paths`），**仓库中该目录当前不存在**；可见 MCP 在 `aiPlat-core/mcps/`、`workspace_seeds/mcps`、`~/.aiplat/mcps` |
| 类名 `McpManager` / 「Tool Router」组件 | 旧根文、部分叙述 | 类名为 `MCPManager`；工具主路径为 `sys_tool_call` + PolicyGate，无独立 Tool Router 类 |
| CoreFacade / platform 仍标成 **To-Be** | `aiPlat-core/docs/by-role/architect/index.md` 文首 | **As-Is**：platform 经 CoreFacade；`core/server.py` 仍是 core HTTP 入口，但是门面模式已落地，不是「平台化前」唯一叙事 |
| `architecture/system-overview.md` 标题像总览 | 该文件 | 实为 **2026-06 知识库本体**专题（v2.1），易与「core 总览」混淆 |
| `ARCHITECTURE_STATUS` 「唯一真相」 | 文首自称 | 最后更新 **2026-11-14**；其后 digital_human Phase E/F、evo_compute、L7 探针等未在该文滚动 — 子系统状态以代码 + CAPABILITIES + 跨层 contract clause-sync 为准，本文作索引而非自动新鲜 |

### 3.3 根导航曾放大的缺口（旧 layer1 文未覆盖）

下列为现 Layer 1 重要面，旧「layer1-latest」几乎未写；**请直接读子仓/契约，勿从本指针臆补**：

- `CoreFacade`、syscall 三通道、`ExecutionRequest` 分发  
- `core/apps/*`（含 `digital_human`）与 `apps.yaml` 出生规则  
- Pipeline / Ontology / Knowledge / ContextBus / Quality / `evo_compute` / ActionRegistry  

## 4. 维护约定

1. 改 Layer 1 **行为** → 先改代码，再同步 `aiPlat-core/docs/contracts/*` 与必要分册；跨层影响 → `system-architecture-contract.md` clause-sync。  
2. **禁止**在本文件恢复长篇 As-Is 架构复述。  
3. 抽检结论过期时只更新 §3 与 `last_reviewed`。
