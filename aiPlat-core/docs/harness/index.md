---
doc_type: Index
last_reviewed: 2026-12-01
status: active
---

# Harness 智能体框架（设计真值：以代码事实为准）

> ⚠️ **实现状态提示（As-Is vs To-Be）**：本文档以 **当前代码事实（As-Is）** 为准进行描述，并明确标注 **To-Be（规划项）**。  
> 接线分级起步集：[As-Is 接线矩阵](./as_is_wiring_matrix.md)（`wired_closed_loop` / `wired_record_only` / `dead_path` / `to_be_doc_only`）。  
> 状态口径与可追溯规则参见：[架构实现状态](../ARCHITECTURE_STATUS.md)。
>
> **Phase 7 已修复**：
> - ✅ ReActAgent/PlanExecuteAgent 委托 `super().execute()` → Loop 驱动
> - ✅ HeartbeatMonitor 通过 `asyncio.ensure_future` 启动
> - ✅ Coordination 模式接入 MultiAgent（Pipeline/FanOut/ExpertPool/ProducerReviewer/Supervisor/Hierarchical）
> - ✅ 三种状态类型统一（AgentState→TypedDict、AgentLifecycleState）
>
> **Phase 9 新增模块**（详细设计见 [design/kernel_orchestrator/](../design/kernel_orchestrator/)）：
> - `kernel/` — 核心执行契约（ExecutionRequest/ExecutionResult）
> - `syscalls/` — 系统调用层（LLM/Tool/Skill 调用）
> - `engines/` — 执行引擎抽象（LoopEngine 等）
> - `gates/` — 门控系统（ContextGate/PolicyGate/ResilienceGate/TraceGate）
> - `orchestration/` — 编排器（生成执行计划）
> - `learning/` — 学习工件系统（版本化、可追溯、可回滚）
> - `assembly/` — 组装器（ContextAssembler/PromptAssembler）
>
> **仍需注意（As-Is）**：
> - `interfaces/` 下 IAgent/ISkill/ITool/ILoop 以 ABC 为主（接口层本身不提供具体实现）；具体实现位于 `core/apps/*` 与 `core/harness/execution/*`。
> - LangGraph StateGraph 已修复但依赖 langgraph 包；Agent 默认仍是 **Loop-first**。
> - `infrastructure/langchain/` **目录已不存在**；生产 LLM 走 `InfraLLMAdapter`（见 [adapters/llm.md](../adapters/llm.md)、[ARCHITECTURE_STATUS 增量](../ARCHITECTURE_STATUS.md)）。

> 提供 Agent 的完整生命周期管理，包括心跳监控、健康分数计算、状态追踪等核心能力

Harness 是 aiPlat-core 的"操作系统"，为所有核心模块提供基础设施服务。

## Harness 作为 AI Runtime Kernel

`harness` 是 `aiPlat-core` 的统一 AI 运行时内核，其职责类似传统系统中的操作系统内核：负责统一执行模型、上下文装配、调度、运行状态管理和系统调用式能力接入，而不是承载具体业务语义。

Harness 的核心职责包括：
- 定义统一执行语义：`ExecutionRequest`、`run_id`、`status`、`events`、`wait`。
- 组装统一上下文：`AgentContext`、`SkillContext`。
- 统一执行引擎选择与路由。
- 管理 Registry、Syscall、Queue、Runtime 集成。
- 统一接入 Memory、Tool、MCP、外部能力。

Harness 解决的是“任务如何被执行”的问题，而不是“业务上本轮该如何回答”的问题。

### Substrate vs Runtime Kernel（**F3**）

> Phase F 文档收口（kickoff：[`harness-os-infra-phase-f3-kickoff.md`](../../../docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-f3-kickoff.md)）。  
> 代码边界以 F1 allowlist + F2 迁出结果为准，不以本表替代守卫。

```
┌──────────────────────────────────────────────────────────┐
│ apps/  应用面：document / multimodal / agents / tools…   │
│        （回答策略、格式解析、业务半自动 Agent）            │
├──────────────────────────────────────────────────────────┤
│ harness/  Runtime Kernel（机制）                         │
│   F1 allowlist：syscalls / execution / kernel / gates…   │
│   薄 shim 可暂留（如 document/multimodal re-export）      │
├──────────────────────────────────────────────────────────┤
│ infra/  Substrate（设备与供给）                          │
│   exec / secrets / llm clients / OS sandbox 实现         │
└──────────────────────────────────────────────────────────┘
```

| 层 | 定位 | 落点（As-Is） |
| ---- | ------ | --------------- |
| **Substrate（infra）** | 设备与供给：模型客户端、Exec/Sandbox 后端、密钥 Handle/proxy | `aiPlat-infra/`（`infra/exec`、`infra/secrets`、…） |
| **Runtime Kernel（harness）** | 语义与机制：syscall、Session、Gate、Loop、装配、toolset 门禁 | `core/harness/` 中 **F1 allowlist** 包；`tools/toolsets` keep-observe |
| **Apps** | 领域与交付实现：解析/RAG/媒体 Skill/顾问… | `core/apps/*`（F2 迁入）+ platform apps |

**F2 relocate-apps 主线（已结，F2-1..14）** — 实现不得再「出生」在 harness 顶层：

| 原 harness 面 | 现状 |
| -------------- | ------ |
| `document/` / `multimodal/` | → `core/apps/document` / `core/apps/multimodal`（harness 薄 shim） |
| `smoke` / `deployment` / `canary` | → `core/apps/ops/*` |
| `generation` | → `document_intelligence/answer_generator` |
| `agents` kpi/strategy | → `core/apps/agents` |
| `digital_human/` | 实现早在 apps；**F2-12** 删 harness 残渣，`XIAOZHU.md`→apps |
| `tools/` | **keep-observe**：仅 `toolsets` 运行时门禁；Tool 实现在 `apps/tools` |

**MUST NOT（设备实现 — C5② / F3）**：

| 禁止 | 正确路径 |
| ------ | ---------- |
| Harness 内新增直调 docker / bwrap / seatbelt CLI | `Exec Adapter` → `infra.exec` |
| Harness 内直 `import` 生产 `os_sandbox` 实现 | `wrap_os_sandbox_cmd` / infra 实现；禁止再留 harness Compat shim |
| 在 harness 新建产品包或往错放包加文件 | `apps.yaml` + `core/apps/{id}`；守卫 `check_layer_birth.py` |
| 把领域回答策略写进 Loop / syscall | `apps/*` Internal Policy / Agent |

准入表、迁移候选、Q3「季」起算：[`harness-os-infra-phase-f1-allowlist.md`](../../../docs/architecture/plans/harness-os-infra-phase-f1-allowlist.md) + [`harness-f1-allowlist.yaml`](../../../docs/architecture/plans/harness-f1-allowlist.yaml)。

## Harness 职责上界

Harness SHOULD 负责：
- 执行模型统一；
- 运行时调度；
- 上下文装配；
- 生命周期管理；
- 事件与状态输出；
- **toolset 运行时 allow/deny**（`harness/tools/toolsets`，非具体 Tool 实现）。

Harness MUST NOT 负责：
- 文档/视频问答问题分类；
- 检索粒度选择；
- 回答策略选择；
- 多资料比较、视频总结、适用性分析等领域语义决策；
- **容器/沙箱设备实现**（属 infra substrate；见上节）；
- **格式解析 / OCR / 媒体 Skill 正文**（属 `apps/document` / `apps/multimodal`）。

这些能力应由 `apps/*` 下的 Internal Policy / Service 或 Agent 层负责，以避免将业务特化逻辑下沉到运行时内核，导致 Harness 失去通用性与稳定边界。
---

## 一句话定义

**Harness 是 AI 中台的操作系统**——负责 Agent 的生命周期管理、执行循环、协调协作、状态监控、自我进化。

---

## 核心架构

### 8 大核心要素

Harness 框架由 8 个核心要素组成：

| 要素 | 说明 | 实现状态 | 代码位置 |
|------|------|---------|---------|
| **执行引擎** | Agent 执行调度，负责任务的分发和执行 | ✅ 已实现 | `execution/` |
| **协调系统** | 多 Agent 协作调度，管理 Agent 间的交互 | ✅ 已实现 | `coordination/` |
| **观察系统** | 执行状态追踪，实时监控 Agent 运行状态 | ✅ 已实现 | `observability/` |
| **记忆系统** | 上下文和历史管理，维护执行过程中的状态 | ✅ 已实现 | `memory/` |
| **知识系统** | 知识库和检索，支持 RAG 等场景 | ✅ 已实现 | `knowledge/` |
| **工具系统** | Tool 实现在 apps；运行时 toolset 门禁在 harness | ✅ 已实现 | `apps/tools/` + `harness/tools/toolsets`（F2-14） |
| **审批系统** | Human-in-the-Loop 审批，关键决策需人工确认 | ✅ 已实现（最小实现） | `infrastructure/approval/` |
| **钩子系统** | 生命周期钩子和扩展，支持自定义扩展 | ✅ 已实现 | `infrastructure/hooks/` |
| **核心内核** | 执行契约、系统调用、门控 | ✅ Phase 9 新增 | `kernel/` |
| **编排系统** | 任务拆解、执行计划生成 | ✅ Phase 9 新增 | `orchestration/` |
| **学习系统** | 学习工件、版本管理、回滚 | ✅ Phase 9 新增 | `learning/` |

---

## 层次结构

```
┌─────────────────────────────────────────────────────┐
│                    apps/ (应用层)                    │
│              (Agent、Skill、Tool 具体实现)            │
├─────────────────────────────────────────────────────┤
│                  harness/ (操作系统层)               │
│  ┌─────────────────────────────────────────────────┐ │
│  │         interfaces/ (接口定义层)                 │ │
│  │    IAgent, ITool, ISkill, ILoop, ICoordinator     │ │
│  ├─────────────────────────────────────────────────┤ │
│  │         execution/ (执行系统)                   │ │
│  │    Loop, Retry, Policy, LangGraph 编排            │ │
│  │    engines/ (执行引擎抽象)                       │ │
│  │    router.py (执行路由)                          │ │
│  ├───────────┬───────────┬───────────────┐         │
│  │coordination│observability│feedback_loops│       │
│  ├───────────┴───────────┴───────────────┤         │
│  │         kernel/ (核心内核)              │         │
│  │    syscalls/ (LLM/Tool/Skill 调用)     │         │
│  │    gates/ (门控: Context/Policy/Trace)  │         │
│  ├─────────────────────────────────────────────────┤ │
│  │         infrastructure/ (基础设施)      │         │
│  │    Approval, Hooks, Lifecycle, Config   │         │
│  └─────────────────────────────────────────┘       │
│  ┌─────────────────────────────────────────────────┐ │
│  │         orchestration/ (编排系统)               │ │
│  │    orchestrator.py (执行计划生成)                 │ │
│  ├─────────────────────────────────────────────────┤ │
│  │         learning/ (学习系统)                     │ │
│  │    manager.py, pipeline.py (学习工件管理)         │ │
│  ├─────────────────────────────────────────────────┤ │
│  │         assembly/ (组装器)                        │ │
│  │    ContextAssembler, PromptAssembler             │ │
│  └─────────────────────────────────────────────────┘ │
├─────────────────────────────────────────────────────┤
│                  adapters/ (适配器层)                │
│                    (LLM 适配器)                      │
├─────────────────────────────────────────────────────┤
│                  LangGraph (图结构编排)              │
└─────────────────────────────────────────────────────┘
```

---

## 关键设计原理

### 1. 执行循环 - Query → Plan → Act → Validate

**解决的问题**：
- 长任务链中的"静默失败"问题
- 20步任务，单步95%成功率，整体仅36%

**实现（As-Is）**：
- ReAct 执行循环：Reasoning → Acting → Observing（主路径：`execution/loop/`）
- Plan-Execute：规划 + 顺序执行（主路径：`execution/loop/`）
- “Ralph Loop/更严格验证模式”若存在，仅作为 To-Be 概念；需以代码实现为准标注状态（避免写成已实现）。

**Hook 拦截点**：

| 阶段 | 拦截点 | 说明 |
|------|--------|------|
| 循环前 | PreLoop | 初始化状态 |
| 思考前 | PreReasoning | 准备思考 |
| 思考后 | PostReasoning | 验证推理 |
| 行动前 | PreAct | 准备工具调用 |
| 行动后 | PostAct | 验证工具结果 |
| 观察前 | PreObserve | 准备观察 |
| 观察后 | PostObserve | 处理观察结果 |
| 循环后 | PostLoop | 清理和保存 |
| 任务完成前 | Stop | 强制验证 |
| 会话开始时 | SessionStart | 状态恢复 |
| 审批前 | PreApprovalCheck | 审批请求前检查 |
| 审批后 | PostApprovalCheck | 审批结果后处理 |
| 合约检查前 | PreContractCheck | 合约范围检查前 |
| 合约检查后 | PostContractCheck | 合约范围检查后 |
| 范围审查 | ScopeReview | 超出范围时的审查 |

### 2. 心跳监控自动注册

**解决的问题**：
- 实时监控 Agent 的运行状态
- 检测卡死、异常等问题
- 及时发现性能下降

**状态判定规则**：

| 状态 | 判定条件 | 说明 |
|------|----------|------|
| 活跃 | 最后活动时间 < 60秒 | 正常运行 |
| 空闲 | 60秒 ≤ 最后活动时间 < 5分钟 | 暂时空闲 |
| 警告 | 5分钟 ≤ 最后活动时间 < 10分钟 | 可能存在问题 |
| 错误 | 10分钟 ≤ 最后活动时间 < 15分钟 | 明显异常 |
| 停滞 | 最后活动时间 ≥ 15分钟 | 可能已卡死 |

**健康分数计算**：
- 根据状态类型确定基础分数（活跃1.0、空闲0.8、警告0.5、错误0.2、停滞0.0）
- 分数范围 0.0 ~ 1.0，低于 0.5 自动告警

### 3. 多 Agent 协调 - 6 种协作模式

| 模式 | 说明 | 适用场景 |
|------|------|----------|
| **Pipeline** | 流水线模式，顺序处理 | 流程化任务 |
| **Fan-out/Fan-in** | 并行处理，结果汇总 | 可分解的并行任务 |
| **Expert Pool** | 动态选择最合适的 Agent | 多种专业能力 |
| **Producer-Reviewer** | 生成+审核，二次验证 | 质量要求高 |
| **Supervisor** | 中心化调度 | 统一调度的复杂任务 |
| **Hierarchical** | 层级任务拆解 | 大型项目分解 |

> **详细说明**：TriAgent 模式（Planner-Generator-Evaluator）的完整说明见 [Evaluator Architecture](#95-evaluator-architecture评估器架构)。

### 4. 观测驱动控制（Observability-Driven Control）

> L3 核心能力：基于实时观测数据，自动触发控制动作，形成闭环自动化。

**控制回路**：
```
┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐
│  观测   │───▶│  分析   │───▶│  决策   │───▶│  动作   │
│ 采集    │    │ 模式识别 │    │ 规则引擎 │    │ 执行    │
└─────────┘    └─────────┘    └─────────┘    └─────────┘
      ▲                                              │
      └──────────────────────────────────────────────┘
                        反馈闭环
```

**控制规则示例（As-Is 最小闭环）**：

| 观测条件 | 触发动作 | 优先级 |
|---------|---------|--------|
| Token 使用 > 80% 预算 | 触发上下文压缩 | P1 |
| 工具调用失败率 > 20% | 暂停 Agent，请求确认 | P0 |
| Agent 循环 > 10 轮 | 触发 Stop Hook 强制验证 | P1 |
| 连续 3 次相同工具失败 | 标记工具为不可用 | P1 |

---

## 设计补全（Round2）：观测驱动控制（最小闭环规范）

> 目标：把“观测驱动控制”从概念描述落到可实现、可验收、可运维的闭环。

### 1) 最小闭环定义

**采集（Observability）** → **规则评估（Policy）** → **动作执行（Control Action）** → **可观测输出（Events/Logs/Metrics）**

### 2) 指标定义（必须明确来源）

| 指标 | 定义 | 建议采集点 |
|---|---|---|
| tool_error_rate | 最近 N 次工具调用失败率 | ToolResult + HookPhase.POST_TOOL_USE |
| token_budget_used_ratio | 已用 token / 总预算 | LoopState.used_tokens / LoopConfig.max_tokens |
| loop_rounds | 当前 loop 轮数 | LoopState.step_count |

### 3) 规则与动作（最低可用集）

| 条件 | 动作 | 级别 | 备注 |
|---|---|---|---|
| tool_error_rate > 0.2（N>=10） | pause + require_manual | P0 | 输出“为何暂停/需要确认” |
| token_budget_used_ratio > 0.8 | compact_context | P1 | 调用 Memory/Context 压缩策略 |
| loop_rounds > max_steps | stop | P1 | 触发 STOP Hook 并写审计 |

### 4) 接线位置（单一真相）

建议接线顺序：
1. Loop/Graph 产出观测事件（POST_* hooks）
2. PolicyEngine 评估规则（可配置）
3. BaseLoop/Executor 执行动作（pause/compact/stop/deny_tool）

### 5) 验收标准（必须可复现）

1. 构造工具连续失败：达到阈值后，loop 必须暂停并返回 require_manual 语义
2. 构造 token 超预算：必须触发 compact_context，并在事件中记录压缩前后长度变化
3. 构造循环超限：必须触发 stop，并输出 stop reason

---

## 证据索引（Evidence Index｜抽样）

- Loop 主执行链路：`core/harness/execution/loop/`（`BaseLoop.run()` / `ReActLoop._act()`）
- HookPhase 接线与阻断语义：`core/harness/infrastructure/hooks/hook_manager.py`
- ApprovalManager（最小规则集）：`core/server.py`（lifespan 中注册 approval rules）


### 5. 自我进化机制

**解决的问题**：
- Agent 需要根据执行历史自动优化策略
- 静态配置无法适应动态环境

**触发条件**：

| 条件 | 说明 | 默认值 |
|------|------|--------|
| 最小样本 | 需要积累足够执行数据 | 10 次 |
| 性能阈值 | 成功率低于此值触发优化 | 70% |
| 进化间隔 | 避免频繁进化 | 1 小时 |

**进化内容**：
- 参数调整：温度、top_p、max_tokens 等 LLM 参数
- 策略切换：调整工具选择、记忆检索策略
- 能力扩展：注册新技能、启用新工具

### 6. 三层反馈循环系统

**解决的问题**：
- 优化策略的安全性问题
- 如何在不影响生产的前提下验证优化

**层级说明**：

| 层级 | 说明 | 触发条件 |
|------|------|----------|
| **LOCAL** | 本地反馈，快速实验 | 开发/测试环境 |
| **PUSH** | 配置中心，版本管理 | 性能提升 > 10% |
| **PROD** | 生产环境，全局生效 | 通过灰度验证 |

**上升机制**：
- LOCAL 层验证改进后，推送到 PUSH 层
- PUSH 层验证性能达标后，推送到 PROD 层

**下降机制**：
- PROD 层检测异常，自动回滚到上一版本
- PUSH 层可手动回滚到任意历史版本
- LOCAL 层自动回滚，无需人工介入

### 7. 轨迹反哺机制

> Harness 不仅要"干活"，还要记录高质量执行轨迹，反哺模型迭代。

**轨迹类型与价值**：

| 轨迹类型 | 数据价值 | 用途 |
|---------|---------|------|
| **成功轨迹** | 高质量示范 | 用于 RLHF 训练 |
| **失败轨迹** | 负样本 | 用于对齐训练 |
| **边界案例** | 长尾场景 | 用于泛化训练 |

**数据飞轮效应**：
```
高质量 Harness 设计
    ↓
高质量执行轨迹
    ↓
模型能力提升
    ↓
新能力被内生化
    ↓
Harness 设计演进
    ↓
（循环）
```

### 8. 三层管理器分离

| 管理器 | 职责 | 数据生命周期 |
|--------|------|--------------|
| **配置管理器** | 管理 Agent 运行参数 | 持续有效 |
| **性能追踪器** | 记录任务执行指标 | 最近1000条 |
| **历史管理器** | 维护执行轨迹 | 最近100条 |

---

## 九、Harness Engineering 核心原则

### 9.1 Sprint Contract（冲刺合约）

> **核心理念**：在开发前达成明确的功能范围和验收标准协议，确保需求理解一致，减少返工。

**解决的问题**：
- 需求不清晰导致的无限循环
- 验收标准不明确导致的交付争议
- 开发过程中范围蔓延（Scope Creep）

**合约结构**：

| 字段 | 说明 | 示例 |
|------|------|------|
| **功能范围** | 明确要实现的功能 | "实现用户登录功能，包括用户名密码登录和验证码登录" |
| **验收标准** | 可量化的交付条件 | "登录成功率 ≥ 99%，响应时间 < 200ms" |
| **时间约束** | 明确的迭代周期 | "1个Sprint（2周）" |
| **依赖声明** | 外部依赖和前置条件 | "依赖用户中心提供用户数据API" |
| **风险预案** | 已知风险和应对策略 | "若第三方API不可用，则使用本地缓存" |

**合约工作流**：

```
需求输入 → 范围澄清 → 验收标准定义 → 风险评估 → 合约签署 → 开发执行 → 验收交付
                                                                 │
                                                        若验收不通过 → 修复或重新评估范围
```

**在 Harness 中的实现**：
- Agent 启动时创建 ContractContext
- 每个执行步骤检查是否在合约范围内
- 验收标准作为 Stop Hook 的验证条件
- 超出范围时触发 ScopeReview 流程

### 9.2 File-based Communication（文件化通信）

> **核心理念**：通过结构化文件进行 Agent 间通信，确保信息传递的准确性和可追溯性。

**解决的问题**：
- 多 Agent 协作时的信息丢失
- 任务进度和状态不透明
- 交接过程的信息失真

**核心文件类型**：

| 文件类型 | 用途 | 内容 |
|---------|------|------|
| **spec.md** | 需求规格说明 | 功能需求、性能指标、边界条件 |
| **sprint-report.md** | 冲刺报告 | 完成情况、问题、待办 |
| **feedback.md** | 反馈记录 | 问题描述、影响范围、修复建议 |
| **handoff.md** | 交接文档 | 当前状态、后续任务、注意事项 |
| **review.md** | 评审记录 | 评审意见、修改要求、通过状态 |

**文件流转示例**：

```
┌─────────────┐    spec.md    ┌─────────────┐
│  Planner    │ ──────────────▶│ Generator  │
└─────────────┘                └──────┬──────┘
                                       │ code + review.md
                                       ▼
                              ┌─────────────┐
                              │  Evaluator  │
                              └──────┬──────┘
                                     │ feedback.md
                                     ▼
                              ┌─────────────┐
                              │    Loop     │ (根据反馈调整)
                              └─────────────┘
```

**在 Harness 中的实现**：
- ContextService 管理文件生命周期
- Agent 协作时自动生成/读取相关文件
- 文件版本控制和差异对比
- 支持文件模板和自动填充

### 9.3 Value Decay Curve（价值衰减曲线）

> **核心理念**：不同类型的反馈随着时间推移价值衰减速度不同，需要区别对待。

**价值衰减速率**：

```
价值
│
│  Format Affinity (格式亲和性)
│  ╲
│   ╲________ 衰减最快
│    ╲
│     ╲  Capability Complement (能力互补)
│      ╲________ 衰减中等
│       ╲
│        ╲   Feedback Quality (反馈质量)
│         ╲________ 衰减最慢
│          ╲
│           ╲___________________________ 时间
```

| 反馈类型 | 衰减速率 | 原因 | 应用策略 |
|---------|---------|------|----------|
| **Format Affinity** | 最快 | 模型对格式敏感，格式变化导致参考价值下降 | 及时转换为通用格式 |
| **Capability Complement** | 中等 | 能力边界随模型升级变化 | 定期更新能力映射 |
| **Feedback Quality** | 最慢 | 核心反馈原则长期有效 | 长期积累，形成知识库 |

**在 Harness 中的实现**：
- 轨迹数据标注价值衰减类型
- 自动触发格式转换（将 Format Affinity 转为通用格式）
- 定期评估能力映射的有效性
- 反馈质量数据进入长期知识库

### 9.4 Format Affinity（格式亲和性）

> **核心理念**：模型对特定输出格式有偏好，高格式亲和性意味着更好的执行效果。

**格式亲和性维度**：

| 维度 | 说明 | 影响 |
|------|------|------|
| **结构亲和性** | 对特定输出结构的偏好 | JSON > Markdown > 纯文本 |
| **风格亲和性** | 对语言风格的偏好 | 简洁 > 冗长、正式 > 口语 |
| **长度亲和性** | 对输出长度的偏好 | 适中对齐模型上下文窗口 |
| **示例亲和性** | 对 Few-shot 示例的响应 | 有示例 > 无示例 |

**格式优化策略**：

| 策略 | 说明 | 适用场景 |
|------|------|----------|
| **格式锁定** | 固定输出格式，减少变化 | 稳定性要求高的任务 |
| **格式渐进** | 从简单到复杂递进 | 复杂任务，分步处理 |
| **格式反馈** | 根据执行结果调整格式 | 需要优化的任务 |
| **格式模板** | 提供标准化模板 | 批量任务，保持一致 |

**在 Harness 中的实现**：
- ModelService 分析模型的格式偏好
- PromptService 自动适配最佳格式
- 格式亲和性纳入轨迹评估指标
- 支持格式配置的动态调整

### 9.5 Evaluator Architecture（评估器架构）

> **核心理念**：Planner-Generator-Evaluator 三智能体架构，通过评估器实现动态验证和迭代优化。

**TriAgent 架构详解**：

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│   Planner   │───▶│  Generator  │───▶│  Evaluator  │
│   需求扩展   │    │   增量实现   │    │   动态测试   │
└─────────────┘    └─────────────┘    └─────────────┘
      │                  │                  │
      ▼                  ▼                  ▼
  ┌─────────┐       ┌─────────┐       ┌─────────┐
  │需求分析  │       │代码生成  │       │结果验证  │
  │任务拆解  │       │测试编写  │       │质量评估  │
  │计划制定  │       │文档更新  │       │反馈生成  │
  └─────────┘       └─────────┘       └─────────┘
```

| Agent | 职责 | 输入 | 输出 |
|-------|------|------|------|
| **Planner** | 需求理解和任务规划 | 用户需求、spec.md | 任务列表、执行计划 |
| **Generator** | 增量实现和自测 | 任务列表、plan | 代码、单元测试 |
| **Evaluator** | 结果验证和质量评估 | 代码、测试用例 | 验证报告、反馈 |

**Evaluator 评估维度**：

| 维度 | 指标 | 阈值 |
|------|------|------|
| **正确性** | 测试通过率 | ≥ 95% |
| **性能** | 响应时间、吞吐量 | 符合 spec 要求 |
| **可维护性** | 代码复杂度、重复度 | 符合团队标准 |
| **安全性** | 漏洞扫描、权限检查 | 无高危漏洞 |

**循环机制**：
- Generator 输出 → Evaluator 评估 → 通过? → 结束
- 不通过 → 反馈给 Generator → 重新实现 → 再次评估
- 最大循环次数：3次，超过则升级处理

### 9.6 Build to Delete（设计目标）

> **核心理念**：随着模型能力提升，Harness 应逐步"瘦身"，删除不必要的约束。

**核心观点**：
- **模型决定 Agent 的上限，Harness 决定 Agent 的下限**
- 好的 Harness 设计应该能随着模型进化而简化
- 为 Opus 4.5 设计的厚重 Harness，在 Opus 4.6 上可能被大幅简化

**实践原则**：
- 定期审视当前 Heavy Harness 在新模型上是否过于复杂
- 优先使用"软约束"（Hook），而非"硬编码"（强制规则）
- 保留可删除的"可选层"，而非不可逆的"必选层"

---

## 与其他模块的关系

| 模块 | 关系 |
|------|------|
| **apps/agents** | 基于 Harness 构建，继承生命周期管理能力 |
| **apps/skills** | 使用 Harness 执行循环和工具系统 |
| **apps/tools** | 通过 Harness 自动注入追踪器 |
| **harness/memory** | Harness 提供短期记忆能力 |
| **harness/services** | Harness 依赖 services 提供公共服务 |
| **harness/interfaces** | 各模块实现统一接口 |
| **adapters/llm** | LLM 适配器提供模型能力 |

---

## 相关文档

- [执行系统](./execution.md) - Agent 循环、重试、Hooks、LangGraph 集成
- [协调系统](./coordination.md) - 多 Agent 协作模式
- [观察系统](./observability.md) - 监控、告警、扩缩容
- [反馈循环](./feedback-loops.md) - LOCAL/PUSH/PROD 三层反馈
- [基础设施](./infrastructure.md) - LangChain 集成、配置、生命周期
- [接口定义](./interfaces.md) - 统一接口规范
- [Context 管理](./context.md) - 上下文压缩与双记忆架构
- [安全审计](./security.md) - Agent 安全扫描与防护
- [审批系统](../framework/patterns.md#75-实现) - Human-in-the-Loop 审批机制
- [应用层文档](../apps/index.md) - Agent、Skill、Tool 具体实现
- [适配器文档](../adapters/llm.md) - LLM 适配器

---

*最后更新: 2026-04-14*
