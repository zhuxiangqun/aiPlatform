---
doc_type: Index
last_reviewed: 2026-11-30
status: active
authority: supporting
---

# 架构总览（设计真值：以代码事实为准）

> 本文档描述 **As-Is（当前实现）** 与 **To-Be（目标演进）** 的整体架构关系。  
> 所有关键断言需满足可追溯规则，统一口径参见：[`ARCHITECTURE_STATUS.md`](../ARCHITECTURE_STATUS.md)。  
> 根侧 Layer 1 指针（含 2026-11-30 抽检）：[`docs/architecture/core/core-layer1-latest.md`](../../../docs/architecture/core/core-layer1-latest.md)。  
> 专题文 [`system-overview.md`](./system-overview.md) 已 **stub → `_archive`**（本体历史总览），不是本页的替代。

## 实现状态提示（As-Is vs To-Be）

- **As-Is（当前实现）**：核心执行主路径以 **Harness Loop（ReActLoop/PlanExecuteLoop）** 为主；LangGraph 子系统已存在并用于部分图执行/收敛评估，但尚未作为唯一主路径统一收敛。
- **To-Be（目标演进）**：逐步收敛为 **Graph-first（LangGraph StateGraph）** 作为主编排，Loop 作为图节点策略之一，并具备可持久化 checkpoint 与 replay/resume 语义。

## aiPlat-core 分层职责（Runtime / Policy / Agent / Skill / Facade）

`aiPlat-core` 不是简单的“模型调用集合”或“技能仓库”，而是以统一运行时为基础，组织 Agent、Skill、Memory、Context、Queue、Run/Event 等能力，形成可执行、可追踪、可扩展的 AI 核心层。

建议将 `aiPlat-core` 理解为五层结构：

1. `Harness Runtime`
   负责统一执行内核，包括 run/event/wait、上下文装配、registry、syscall、队列与运行时集成。
2. `Internal Policy / Service`
   负责问题分析、检索路由、回答策略、会话上下文整理等领域通用决策。
3. `Agent`
   负责会话/任务编排，连接上下文、策略层与执行能力层。
4. `Skill`
   负责单一职责、明确输入输出的执行能力。
5. `API Facade / CoreFacade`
   对外：platform 经 `CoreFacade`；core 仍有 `server.py` REST 管理/执行入口（**无产品级 gRPC**）。

该分层的核心目标是：
- 将“运行时共性机制”与“业务语义决策”分离；
- 将“会话协调”与“能力执行”分离；
- 将“对外协议层”与“核心执行层”分离。

## 各层边界（MUST / MUST NOT）

### Harness Runtime
- MUST：提供统一 run/event/wait/context/runtime 能力。
- MUST：作为 Agent、Skill、Memory、Tool/MCP 的统一执行内核。
- MUST NOT：承载资料问答、视频问答、多资料比较等业务语义决策；MUST NOT 硬编码业务角色/artifact key。

### Internal Policy / Service
- MUST：提供问题分析、检索路由、回答策略、会话级领域决策。
- SHOULD：保持低副作用、可测试、可解释。
- MUST NOT：替代 Skill 承担底层执行细节。

### Agent
- MUST：作为会话/任务编排器，负责上下文协调、策略调用、能力调度与结果整合。
- MUST NOT：直接实现复杂底层检索、索引、切片、存储细节。

### Skill
- MUST：提供单一职责、明确输入输出、可复用的执行能力。
- MUST NOT：承担系统级高层策略决策。

### API Facade
- MUST：保持薄入口；platform→core 经 CoreFacade；请求校验、身份透传、执行请求组装。
- MUST NOT：在 platform 内重实现 core 策略；MUST NOT 宣称未实现的 gRPC/GraphQL 产品面。

---

## 一、整体架构图（As-Is · 2026-11-30）

```
外部 / 管理端
    │  REST（platform JWT/API key）
    ▼
┌──────────────────────────────────────────────────────────────┐
│ aiPlat-platform                                              │
│  apps/* API · builder · governance · auth                    │
└───────────────────────────┬──────────────────────────────────┘
                            │ CoreFacade（唯一门面）
                            ▼
┌──────────────────────────────────────────────────────────────┐
│ aiPlat-core                                                  │
│  ┌─ api/core_facade.py · server.py（core REST / 诊断）──────┐ │
│  ├─ apps/  agents · skills · tools · mcp · fde · eval      │ │
│  │         digital_human/service · …（业务模块，apps.yaml） │ │
│  ├─ harness/  loop（主）· langgraph（辅）· syscalls · gates │ │
│  │            memory · evo_compute · infrastructure/*      │ │
│  │            InfraLLMAdapter / Embedding / … → infra      │ │
│  └─ engine/  agents · skills · eval_sets（内置资产）       │ │
└───────────────────────────┬──────────────────────────────────┘
                            ▼
┌──────────────────────────────────────────────────────────────┐
│ aiPlat-infra  ModelManager · LLMClient · 存储/向量等         │
└──────────────────────────────────────────────────────────────┘
```

要点：
- **Loop-first**：`harness/execution/loop/`；LangGraph 在 `execution/langgraph/graphs/` 作图路径。
- **LLM**：`InfraLLMAdapter`（非 per-provider `openai_adapter.py`）；`core/adapters/llm` 仅 base/mock/scripted。
- **已删除路径**：`harness/infrastructure/langchain/` 目录不存在——旧文勿再引用。

---

## 二、Harness 作为操作系统的体现

### 2.1 操作系统类比

| OS 概念 | Harness 实现 | 说明 |
|---------|-------------|------|
| 进程 | Agent 实例 | 独立执行单元 |
| 调度器 | Execution Loop / PipelineEngine | 任务调度 |
| 文件系统 | Memory / Knowledge | 存储与检索 |
| 设备驱动 | Tools / MCP | 外部能力 |
| 系统监控 | Observability / ExecutionStore | 轨迹与审计 |
| 权限 | PolicyGate / PermissionManager | 安全门控 |
| 系统调用 | `syscalls/`（llm/tool/skill…） | 统一 syscall |

---

## 三、执行子系统位置（As-Is）

### 3.1 主路径：Harness Loop

```
harness/execution/loop/     ← ReActLoop / PlanExecuteLoop（Agent 默认）
harness/syscalls/           ← sys_llm_generate / sys_tool_call / …
harness/infrastructure/gates/  ← PolicyGate 等
```

### 3.2 辅路径：LangGraph

```
harness/execution/langgraph/
├── graphs/   react.py · multi_agent.py · tri_agent.py · pipeline.py · …
├── nodes/    reason / act / observe …
├── executor.py · core.py · callbacks.py
```

### 3.3 关系（一句话）

**As-Is**：Agent 默认 `BaseAgent.execute()` → Loop；图场景走 LangGraph。  
**To-Be（规划）**：Graph-first 收敛——不得写成已完成。

---

## 四、数据流示例（Agent · Loop-first）

```
Caller → platform/core REST
  → AgentManager / Registry
  → BaseAgent.execute(context)
  → ReActLoop.run(state)
       → sys_llm_generate（推理）
       → sys_tool_call / sys_skill_call（行动，经 PolicyGate）
       → 观察结果写回 state
  → ExecutionStore 落痕
```

（图执行时改为 `execution/langgraph` 的 StateGraph；仍经同一 syscall/门控族。）

---

## 五、关键集成点

| 集成点 | 位置（As-Is） | 说明 |
|--------|---------------|------|
| 门面 | `core/api/core_facade.py` | platform→core |
| 模型 | `harness/infrastructure/infra_llm_adapter.py` | → infra ModelManager |
| 图编排 | `harness/execution/langgraph/` | 辅路径 |
| 工具 | `apps/tools/` + `sys_tool_call` | 非独立 Tool Router 类 |
| MCP | `apps/mcp/` + `MCPManager` | SSE/HTTP/stdio |
| 记忆 | `harness/memory/` | 含可选 langchain_adapter |
| 业务模块 | `apps/{fde,eval,digital_human,…}` | 出生规则见 apps.yaml |

---

## 六、文档导航

- [架构实现状态](../ARCHITECTURE_STATUS.md)（含 11-15→11-30 增量）
- [文档保真度审计](../DOC_FIDELITY_AUDIT_2026-11-30.md)
- [执行系统](../harness/execution.md)
- [应用层](../apps/index.md)
- 跨层契约：根 `docs/architecture/system-architecture-contract.md`

---

*最后更新: 2026-11-30*
