---
doc_type: Reference
last_reviewed: 2026-11-30
status: active
authority: reference
---

# 架构实现状态

> 本文档是 aiPlat-core **子系统实现状态索引**（须带证据）。  
> **不是**自动滚动的全仓新鲜度 SoT：跨层变更看根 `system-architecture-contract.md` clause-sync；能力有无看 `AIPLAT_CAPABILITIES.md`；文档保真度全表见 [`DOC_FIDELITY_AUDIT_2026-11-30.md`](./DOC_FIDELITY_AUDIT_2026-11-30.md)；导航指针见根 `docs/architecture/core/core-layer1-latest.md`。  
> 历史大段（Phase 7–10 / Tool 对账）截至 **2026-11-14** 仍有效。下方 **「增量对账 2026-11-15 → 2026-11-30」** 为本次补录。

## 可追溯断言规则（必须遵守｜适用于全仓 docs）

为避免“文档宣称 ≠ 代码事实”与同主题多处矛盾，本文件中所有关键结论必须满足以下规则（适用于：

- `aiPlat-core/docs/**`
- `aiPlat-infra/docs/**`
）：

1) **每条关键结论必须提供证据**（至少其一）：
   - **代码入口**：文件路径 + 关键类/函数名
   - **验证方式**：测试用例路径或可执行命令
2) **同一主题只允许一个最终结论**：若发现多处描述冲突，必须合并为单一结论，并在原位置修订。
3) **状态标记与端到端可用性一致**：
   - ✅：可运行且有基本验证方式
   - ⚠️：可运行但存在已知问题（需写明限制）
   - 🔧：结构存在但未接通（需写明缺失桥接点）

### As-Is / To-Be 写作规范（新增）

为支持“先修订设计文档、再改程序”的工程流程，所有设计文档必须显式区分：

- **As-Is（当前实现）**：以代码事实为准；必须给出证据（代码入口/测试/命令）
- **To-Be（目标架构）**：规划项；必须标注为“规划/未来工作”，并说明预计接线点或受影响模块

禁止将 To-Be 的设想写成 As-Is 的既成事实。

### 证据索引模板（新增）

建议在每份设计文档末尾追加“证据索引（Evidence Index）”，最小包含：

- 代码入口（文件路径 + 关键类/函数）
- 测试/命令（pytest 路径或可执行命令）
- 相关配置（如 env var、config file）——可选

## 状态标记说明

| 标记 | 含义 |
| ------ | ------ |
| ✅ 已实现 | 代码存在且功能可用 |
| ⚠️ 部分实现 | 代码存在但有已知问题，不能端到端运行 |
| 🔧 结构存在 | 代码框架存在但关键桥接缺失，无法实际运行 |
| ❌ 未实现 | 代码不存在或仅是接口定义（ABC） |
| 📝 仅文档 | 文档描述了功能但无对应代码 |
| 🩹 已修复 | 之前断裂，现已桥接 |

---

## 架构决策记录

> 以下决策由 2026-04-15 架构审计后做出，影响后续所有实现。

### 决策 1：命名空间统一

**决策**：所有 Skill/Agent 的 `id` 字段即为语义名称（如 `text_generation`、`react_agent`），不再使用 UUID 风格 ID。Manager 和 Registry 共享同一键空间。

**影响**：

- 种子数据 ID 统一：`skill-planning` → `task_planning`，`agent-react-01` → `react_agent` 等
- `SkillManager.create_skill()` 和 `AgentManager.create_agent()` 生成 ID 时使用名称化为下划线格式
- `SkillExecutor.execute(skill_id)` 和 `AgentRegistry.get(agent_id)` 使用同一键

### 决策 2：Agent 执行路径

**决策**：方案A — Harness Loop 驱动。**主要 Agent（ReAct/PlanExecute/MultiAgent/RAG 等）**通过 `BaseAgent.execute() → self._loop.run(state, config)` 执行；**ConversationalAgent** 作为对话简化路径可保留 `execute()` override（通过 `sys_llm_generate()` 调用模型），但必须在文档中明确标注其“非 Loop 驱动”的合理性与边界。

**影响**：

- ReActAgent 的自建推理循环迁移到 ReActLoop._reason/_act/_observe
- PlanExecuteAgent 的自建规划逻辑迁移到 PlanExecuteLoop
- ConversationalAgent 作为对话简化路径保留 override：通过 `sys_llm_generate()` 调用模型（不走 Loop）
- BaseAgent._loop 不再是死代码

**证据**：

- 代码入口：
  - `core/apps/agents/base.py: BaseAgent.execute()`
  - `core/harness/execution/loop/: create_loop() / ReActLoop / PlanExecuteLoop`
  - `core/apps/agents/react.py: ReActAgent.execute()`（委托 `super().execute()`）
  - `core/apps/agents/plan_execute.py: PlanExecuteAgent.execute()`（委托 `super().execute()`）
  - `core/apps/agents/conversational.py: ConversationalAgent.execute()`（保留 override）

### 决策 3：LangGraph 角色

**决策**：修复集成；**当走图执行时**以 LangGraph StateGraph 为图路径。  
**As-Is（2026-11）澄清**：Agent 默认仍是 **Harness Loop-first**（决策 2）；LangGraph 用于部分图/收敛评估，**不是**全体 Agent 唯一主路径。

**影响**：

- AgentState 从 @dataclass 改为 TypedDict
- 修复 `from langgraph.nodes import Node` 错误 import
- `_run_fallback` 仍保留作为降级路径

### 决策 4：Manager → Registry 桥接

**决策**：`SkillManager.create_skill()` 调用 `_bridge_to_registry()` 将 SkillInfo 同步注册到 SkillRegistry。`AgentManager.create_agent()` 同理。

**影响**：

- CRUD 创建的 Skill/Agent 立即可执行
- 种子数据在 `_seed_data()` 结尾时也桥接到 Registry

---

## 核心断裂点修复进度

### 断裂 1：管理层 ↔ 执行层 — 🩹 已修复

```
SkillManager (CRUD)  → _bridge_to_registry() →  SkillRegistry (执行)
AgentManager (CRUD)  → _bridge_to_registry() →  AgentRegistry (执行)
```

| 操作 | 管理层 | 执行层 | 桥接？ |
| ------ | -------- | -------- | -------- |
| 创建 Skill | SkillManager.create_skill() → SkillInfo | SkillRegistry 自动注册 BaseSkill | ✅ |
| 创建 Agent | AgentManager.create_agent() → AgentInfo | AgentRegistry 自动注册 Agent | ✅ |
| 种子数据 Skill | SkillManager._seed_data() | SkillRegistry.seed_data() 创真实实例 + bridge | ✅ |
| 种子数据 Agent | AgentManager._seed_data() | AgentRegistry 通过 bridge 注册 | ✅ |
| 发现 Skill | SkillDiscovery 扫描 SKILL.md | 注册为 _GenericSkill 到 Registry | ✅ |
| 发现 Agent | AgentDiscovery 扫描 AGENT.md | 注册为 Agent 到 Registry | ✅ |
| 执行 Skill | SkillExecutor 查 SkillRegistry | Registry 有真实 BaseSkill 实例 | ✅ |
| 执行 Agent | server.py 查 AgentRegistry | Registry 有真实 Agent 实例 | ✅ |

### 断裂 2：Harness Loop ↔ Agent — 🩹 已修复

ReActAgent 和 PlanExecuteAgent 的 `execute()` 委托给 `BaseAgent.execute()`，后者在运行前将 model/tools/skills 注入 loop 并调用 `self._loop.run()`。ConversationalAgent 保留 override（单次 LLM 调用不需要 Loop）。

**证据**：

- 代码入口：`core/apps/agents/base.py: BaseAgent.execute()`（注入 model/tools/skills 后运行 loop）

### 断裂 3：SkillContext.tools 注入 — 🩹 已修复

`SkillExecutor._execute_inline()` 从 skill 的 `config.metadata['tools']` 提取工具名注入 `SkillContext.tools`；`execute_skill` endpoint 创建含 tools 的 `SkillContext`。

### 断裂 4：server execution/history 持久化 — 🩹 已修复（P0-EXECSTORE-001）

此前 `core/server.py` 使用进程内 dict（`_agent_executions/_agent_history/_skill_executions`）保存执行记录，服务重启后查询丢失，且 skill 查询接口存在“未写入 dict”的断裂。

**修复**：引入 SQLite `ExecutionStore`，在 FastAPI lifespan 初始化，并将以下 API 查询端优先读 SQLite（保留内存回退）：

- `GET /api/core/agents/executions/{execution_id}`
- `GET /api/core/agents/{agent_id}/history`
- `GET /api/core/skills/executions/{execution_id}`
- `GET /api/core/skills/{skill_id}/executions`

**证据**：

- 代码入口：
  - `core/services/execution_store/: ExecutionStore`
  - `core/server.py: lifespan()`（初始化 ExecutionStore）
  - `core/server.py: execute_agent()/execute_skill()`（best-effort 落库）
- 验证方式：
  - `pytest -q core/tests/unit/test_persistence/test_execution_store.py`
  - `pytest -q core/tests/integration/test_execution_store_api.py`

### 断裂 7：ExecutionStore 缺少 schema 迁移/清理策略/Checkpoint 持久化 — 🩹 已修复（P2-EXECSTORE-EXT-001）

此前 ExecutionStore 仅提供最小落库能力，但缺失：

- **schema_version 与迁移机制**：未来加表/加列难以安全升级。
- **清理策略（retention）**：执行历史与 checkpoint 可能无限增长。
- **LangGraph checkpoint 持久化接线**：GraphConfig.enable_checkpoints 仅写入内存 trace，不可重启恢复/回溯。

**修复**：

1) ExecutionStore 增加 schema 迁移机制（幂等）：`aiplat_meta(schema_version)` + `schema_migrations`，当前版本为 `v2`（新增 graph_runs/graph_checkpoints）。
2) 增加 retention 清理策略（best-effort）：
   - `AIPLAT_EXECUTION_DB_RETENTION_DAYS`：按时间删除（created_at/start_time）
   - `AIPLAT_EXECUTION_DB_MAX_ROWS_PER_ENTITY`：每实体（agent_id/skill_id/graph_name）保留最近 N 条
   - `AIPLAT_EXECUTION_DB_PRUNE_ON_START` / `AIPLAT_EXECUTION_DB_VACUUM_ON_PRUNE`
3) 增加 graph_runs/graph_checkpoints 表与最小 API（start/finish/add_checkpoint/list）。
4) LangGraph 执行路径启用 callbacks（GraphConfig.enable_callbacks），server lifespan 注册全局 callback handler，将 GRAPH_START/CHECKPOINT/GRAPH_END best-effort 落库到 ExecutionStore。

**证据**：

- 代码入口：
  - `core/services/execution_store/: ExecutionStore.init()/prune()/start_graph_run()/add_graph_checkpoint()`
  - `core/harness/execution/langgraph/core.py: CompiledGraph.execute()`（trigger callbacks + graph_run_id）
  - `core/server.py: lifespan()`（注册 LangGraph 回调落库 handler）
- 验证方式：
  - `pytest -q core/tests/unit/test_persistence/test_execution_store_ext.py`

### 断裂 8：TraceService 仅内存态/缺少查询 API — 🩹 已修复（P2-TRACESTORE-001）

此前 TraceService 记录 trace/span/event 仅存在内存对象中，缺少：

- 统一持久化（与 ExecutionStore/GraphRuns 协同）
- 查询接口（无法按 trace_id 回溯，无法分页浏览）

**修复**：

1) ExecutionStore schema 升级为 `v3`：新增 `traces` / `spans` 表（attributes/events JSON）。
2) TraceService 支持可选持久化后端（ExecutionStore），在 start/end trace/span 及 event/attribute 更新时 best-effort 写入 DB。
3) 新增最小查询 API：
   - `GET /api/core/traces`（分页、可按 status 过滤）
   - `GET /api/core/traces/{trace_id}`（含 spans）
   - `GET /api/core/graphs/runs/{run_id}`
   - `GET /api/core/graphs/runs/{run_id}/checkpoints`

**证据**：

- 代码入口：
  - `core/services/execution_store/`（v3 migrations + upsert_trace/upsert_span/get_trace/list_traces）
  - `core/services/trace_service.py`（持久化写入 + TraceServiceTracer）
  - `core/server.py`（新增 trace/graph 查询 API + tracer wiring）
- 验证方式：
  - `pytest -q core/tests/unit/test_persistence/test_execution_store_trace.py`
  - `pytest -q core/tests/integration/test_trace_api.py`

### 断裂 9：Checkpoint 缺少 restore/resume 语义 + execution_id 与 trace_id 未关联 — 🩹 已修复（P2-RESUME-001）

此前存在两类断裂：

- **Checkpoint 不可恢复执行**：checkpoint state 未显式包含 `current_node`，且 CompiledGraph 固定从 entry_point 开始，无法从 checkpoint 继续。
- **execution_id 与 trace_id 断链**：即便 Trace/Span 已落库，也难以定位某次 agent/skill 执行对应哪条 trace。

**修复**：

1) ExecutionStore schema 升级为 `v4`：
   - `graph_runs` 增加 `parent_run_id / resumed_from_checkpoint_id`（恢复链路）
   - `agent_executions / skill_executions` 增加 `trace_id`（执行与 trace 关联）
2) CompiledGraph 执行语义增强：
   - state 中写入/更新 `current_node`，checkpoint state 可携带恢复点
   - 若 initial_state 已包含 `current_node`，则从该节点继续执行（restore/resume）
3) 新增 Graph restore/resume API：
   - `GET /api/core/graphs/runs/{run_id}/checkpoints/{checkpoint_id}`
   - `POST /api/core/graphs/runs/{run_id}/resume`（基于 checkpoint 创建新 run 并返回恢复状态）
4) 在 agent/skill 执行路径中创建 Trace 并回写 trace_id 到 execution_record（best-effort），实现 execution↔trace 关联。

**证据**：

- 代码入口：
  - `core/services/execution_store/`（v4 migrations + resume_graph_run/get_graph_checkpoint + trace_id 列）
  - `core/harness/execution/langgraph/core.py: CompiledGraph.execute()`（current_node 恢复）
  - `core/server.py`（graphs resume API + execute_agent/execute_skill 写入 trace_id）
- 验证方式：
  - `pytest -q core/tests/unit/test_harness/test_execution/test_langgraph_resume.py`
  - `pytest -q core/tests/integration/test_graph_resume_api.py`

### 断裂 10：resume 仅返回 state / callbacks 未落库（register_global 缺失）— 🩹 已修复（P2-RESUME-EXEC-001）

此前仍存在“看似有 checkpoint/回调，但无法形成可用闭环”的问题：

- `CallbackManager` 缺少 `register_global()` 方法，导致 server lifespan 中的落库 handler 注册失败（被 try/except 吞掉），checkpoint 实际未写入 SQLite。
- `/graphs/runs/{run_id}/resume` 仅创建新 run 并返回恢复 state，上层无法直接“恢复并继续执行”（缺少一键闭环）。

**修复**：

1) 为 `CallbackManager` 增加 `register_global()`，确保 GRAPH_START/CHECKPOINT/GRAPH_END 事件可被进程级 handler 捕获并落库。
2) 修复 ReasonNode prompt 的 f-string 花括号转义问题（`{json_or_text}` → `{{json_or_text}}`），避免执行时报 NameError。
3) 引入 CompiledGraph-based ReAct 参考实现（不依赖外部 langgraph），并提供闭环 API：
   - `POST /api/core/graphs/compiled/react/execute`
   - `POST /api/core/graphs/runs/{run_id}/resume/execute`
   该路径可触发 callbacks→写入 ExecutionStore（graph_runs/graph_checkpoints），并支持从 checkpoint state（current_node）继续执行。

**证据**：

- 代码入口：
  - `core/harness/execution/langgraph/callbacks.py: CallbackManager.register_global()`
  - `core/harness/execution/langgraph/compiled_graphs/react.py: create_compiled_react_graph()`
  - `core/server.py`（compiled graph execute + resume/execute API）
- 验证方式：
  - `pytest -q core/tests/integration/test_compiled_react_resume_execute_api.py`

### 断裂 11：ReActGraph/LangGraphExecutor 无法形成闭环 + execution↔trace 缺少联查 + resume 缺少幂等/权限 — 🩹 已修复（P2-CLOSELOOP-001）

在 Round12 之前，闭环能力仍局限于“compiled_react 参考路径”，并存在三类剩余问题：

1) **推广缺失**：`graphs/react.py` 的 ReActGraph 仍尝试实例化 TypedDict（运行期错误），`UnifiedExecutor/LangGraphExecutor` 走该路径会失败；同时缺少统一的 callbacks/checkpoints 口径。
2) **联查缺失**：已有 trace_id 字段写入 execution 记录，但缺少 API 支持按 execution_id 获取 trace，或按 trace_id 反查 executions。
3) **resume 语义不完整**：重复 resume 同一 checkpoint 会创建多条 run 记录；且缺少按 graph_name 的权限约束（用户可随意 resume/execute）。

**修复**：

1) 将 `ReActGraph.run()` 默认实现切换为内部 CompiledGraph 引擎（支持 callbacks/checkpoints），并扩展 ReActGraphConfig 支持 enable_checkpoints/checkpoint_interval/enable_callbacks。
2) ExecutionStore 增加联查方法与 API：
   - `GET /api/core/executions/{execution_id}/trace`
   - `GET /api/core/traces/{trace_id}/executions`
3) 强化 resume：
   - ExecutionStore.resume_graph_run 增加幂等：若已存在 parent_run_id+resumed_from_checkpoint_id 的 run，则返回该 run。
   - 新增唯一索引 `idx_graph_runs_resume_unique`（best-effort 创建），并在 resume/resume_execute API 中加入基于 `graph:{graph_name}` 的权限校验（非 system 用户）。

**证据**：

- 代码入口：
  - `core/harness/execution/langgraph/graphs/react.py`（ReActGraph.run 使用 CompiledGraph）
  - `core/services/execution_store/`（resume 幂等 + execution↔trace 联查）
  - `core/server.py`（联查 API + resume 权限校验）
- 验证方式：
  - `pytest -q core/tests/integration/test_execution_trace_link_api.py`
  - `pytest -q core/tests/integration/test_compiled_react_resume_execute_api.py`

### 断裂 5：Tool Calling 解析口径不统一（ACTION 文本不稳定）— 🩹 已修复（P1-TOOLCALL-001）

此前工具调用依赖 LLM 输出自由文本 `ACTION:`，存在：

- 解析脆弱（多余文本/JSON fenced/尾随解释导致解析失败）
- LangGraph / Loop 两套解析逻辑不一致（LangGraph 仅取 tool_name 且丢 args）

**修复**：引入统一解析器 `parse_tool_call()`，约定“结构化优先，ACTION 兜底”：

- 结构化（推荐）：
  - `{"tool":"tool_name","args":{...}}`
  - `{"name":"tool_name","arguments":"{...json...}"}`（兼容 OpenAI style）
- 旧格式（兼容）：
  - `ACTION: tool_name: {json_or_text}`

并接线到：

- `core/harness/execution/loop/: ReActLoop._act()`（Loop-first 主路径）
- `core/harness/execution/langgraph/nodes/` 与 `reason_node.py`（Graph 子系统）

**证据**：

- 代码入口：
  - `core/harness/execution/tool_calling.py: parse_tool_call()`
  - `core/harness/execution/loop/: ReActLoop._act()`（使用 parse_tool_call）
  - `core/harness/execution/langgraph/nodes/`（使用 parse_tool_call）
- 验证方式：
  - `pytest -q core/tests/unit/test_harness/test_execution/test_tool_calling.py`

### 断裂 6：Skill/Tool 路由存在 substring 误触发 — 🩹 已修复（P1-ROUTING-001）

此前存在“只要文本包含名字就执行”的路由逻辑，典型问题：

- `ReActLoop._act()` 在工具未命中时，会对 skills 做 `skill_name in reasoning.lower()` 的 substring 匹配，容易误触发（例如解释文本中提到 skill 名称）。
- `PlanExecuteLoop._execute()` 使用 `tool_name.lower() in action.lower()` / `skill_name.lower() in action.lower()` 来决定执行哪个 tool/skill，属于高风险隐式路由。

**修复**：将 tool/skill 的执行决策统一收敛为“显式路由优先”：

- 新增 `parse_action_call()`：支持显式 `{"skill": "...", "args": {...}}` / `SKILL: ...`，并避免用 substring 推断 skill/tool。
- `ReActLoop._act()`：仅在解析到显式 skill_call 时执行 skill；否则只执行明确的 tool_call（或返回 not found）。
- `PlanExecuteLoop._execute()`：仅当 plan step 里出现显式 JSON（tool/skill）时才执行对应能力；并在 planning prompt 中要求 model 用结构化 JSON 表达需要调用 tool/skill 的步骤。

**证据**：

- 代码入口：
  - `core/harness/execution/tool_calling.py: parse_action_call()`
  - `core/harness/execution/loop/: ReActLoop._act()`（移除 substring skill fallback）
  - `core/harness/execution/loop/: PlanExecuteLoop._plan/_execute()`（移除 substring tool/skill dispatch）
- 验证方式：
  - `pytest -q core/tests/unit/test_harness/test_execution/test_tool_calling.py`

---

## 子系统状态

### Skill 系统

| 组件 | 状态 | 说明 |
| ------ | ------ | ------ |
| SkillManager (CRUD) | ✅ | 创建/读取/更新/删除/启用/禁用 都可用 |
| SkillRegistry | ✅ | seed_data() 创建真实 BaseSkill 实例；Manager → Registry 桥接完成 |
| SkillExecutor | ✅ | Registry 有实例后可执行 Skill |
| BaseSkill 子类 | ⚠️ | TextGeneration/CodeGeneration/DataAnalysis 可用，但 `_model=None` 需注入 |
| _GenericSkill | ✅ | 新增：通用 Skill 实现，用于无专用子类的 Skill |
| SkillDiscovery → Registry | ✅ | lifespan 中自动注册发现结果 |
| SkillManager.execute_skill() | ✅ | 调用 SkillExecutor.execute() 并更新审计记录 |
| Skill 版本管理 | ✅ | create_version/rollback_version/get_versions 端点均可用 |
| Skill Fork Mode | ✅ | _execute_fork() 通过 ConversationalAgent 子 Agent 执行 |
| Skill 权限控制 | ✅ | execute_skill endpoint 调用 PermissionManager.check_permission() |

**证据（抽样）**：

- Skill Fork Mode：
  - 代码入口：`core/apps/skills/executor.py: SkillExecutor._execute_fork()`
  - 测试：`core/tests/unit/test_skills/test_executor_fork.py`
- Skill 版本查询（审计/回滚验证）：
  - 代码入口：`core/server.py: get_skill_version()`
  - 测试：`core/tests/unit/test_skills/test_version_api.py`

### Agent 系统

| 组件 | 状态 | 说明 |
| ------ | ------ | ------ |
| AgentManager (CRUD) | ✅ | 完整 CRUD + 技能/工具绑定 + → Registry 桥接 |
| AgentRegistry | ✅ | 通过 Manager bridge 填充真实 Agent 实例 |
| AgentDiscovery → Registry | ✅ | lifespan 中自动注册发现结果 |
| ReActAgent | ✅ | 委托 super().execute()（Harness Loop 驱动） |
| PlanExecuteAgent | ✅ | 委托 super().execute()（Harness Loop 驱动） |
| ConversationalAgent | ✅ | 保留 execute() override（对话模式不需要 Loop，直接调 model） |
| RAGAgent | ✅ | import 修复 + _model 修复 + 工厂映射 rag→RAGAgent |
| MultiAgent | ✅ | 使用 Harness Coordination Patterns（Pipeline/FanOut/Expert/Producer/Supervisor/HierarchicalDelegation） |
| BaseAgent._loop | ✅ | execute() 注入 model/tools/skills 到 loop 后运行 |

### Tool 系统

| 组件 | 状态 | 说明 |
| ------ | ------ | ------ |
| ToolRegistry | ✅ | 全局单例；启动注册 4 个内置工具 + 约 20 个模块工具 |
| CalculatorTool | ✅ | 真实可用 |
| SearchTool | ✅ | 真实可用（DuckDuckGo） |
| FileOperationsTool | ✅ | 真实 Path/os 实现 |
| CodeExecutionTool | ✅ | `core/apps/tools/code.py`：仅 `infra.exec`（`apps/exec_drivers` 已删）；server lifespan 注册 |
| DatabaseTool | ✅ | SQLite/PostgreSQL/MySQL 三后端实现 |
| BrowserTool | ✅ | `core/apps/tools/browser.py`：Playwright 驱动（缺依赖时运行时报错，非空桩） |
| WebFetchTool | ✅ | 真实实现（aiohttp），server.py lifespan 注册 |
| HTTPClientTool | ✅ | 真实实现（aiohttp），server.py lifespan 注册 |
| Agent 版本管理 | ✅ | create_version/rollback_version/get_versions 端点均可用 |
| PermissionManager | ✅ | execute_agent 和 execute_skill endpoint 均调用 check_permission() |

**证据（抽样）**：

- PermissionManager：
  - 代码入口：`core/apps/tools/permission.py: PermissionManager.grant_permission/check_permission/get_stats`
  - 测试：`core/tests/unit/test_tools/test_permission_manager.py`
- Tool 统一执行封装（追踪/超时/异常/统计）：
  - 代码入口：`core/apps/tools/base.py: BaseTool._call_with_tracking() / ToolRegistry.set_permission_manager()/register()`
  - 测试：`core/tests/unit/test_tools/test_tool_tracking.py`

### Harness 系统

| 组件 | 状态 | 说明 |
| ------ | ------ | ------ |
| Policy Engine | ✅ | 策略规则完整可用 |
| Memory 系统 | ✅ | 短期/工作/情景/语义四层 |
| Knowledge 检索 | ✅ | 默认 semantic 后端；hash 仅作降级 |
| Hook 系统 | ✅ | 修复 PRE_SKILL_USE→POST_SKILL_USE Bug |
| Coordination 模式 | ✅ | 6 种模式（Pipeline/FanOut/Expert/Producer/Supervisor/HierarchicalDelegation）已接入 MultiAgent.execute() 并可被调用 |
| Convergence 检测 | ✅ | 4 种检测器可用，且已接入 LangGraph MultiAgentGraph 收敛评估路径 |
| ReActLoop | ✅ | 实现 _reason/_act/_observe 步骤；支持 ApprovalManager 注入（PRE_TOOL_USE 审批） |
| PlanExecuteLoop | ✅ | _plan() 传 messages 列表给 model；_execute() 完整实现 tool/skill/model 三层执行 |
| HeartbeatMonitor | ✅ | _start_monitor_loop 通过 asyncio.ensure_future 启动 |
| BaseAgent.execute() | ✅ | 执行前注入 model/tools/skills 到 loop |
| ReActAgent.execute() | ✅ | 委托给 super().execute()（Harness Loop 驱动） |
| PlanExecuteAgent.execute() | ✅ | 委托给 super().execute()（Harness Loop 驱动） |
| LangGraph 状态类型 | ✅ | AgentState→TypedDict；PlanningState/ReflectionState/MultiAgentState/TriAgentState→TypedDict |
| LangGraph import | ✅ | 移除错误 `from langgraph.nodes import Node` |
| AgentState 重名 | ✅ | harness/state.py AgentState→AgentLifecycleState（保留别名） |
| RAGAgent | ✅ | 修复 import bug（AgentContext）、self._llm_adapter→self._model、context.query→context.variables |
| ConversationalAgent | ⚠️ | 保留 execute() override（对话模式不需要 Loop）；通过 `sys_llm_generate()` 调用模型 |

**证据（抽样）**：

- Coordination 模式接入：
  - 代码入口：`core/harness/coordination/patterns/base.py: create_pattern() / HierarchicalDelegationPattern`
  - 代码入口：`core/apps/agents/multi_agent.py: MultiAgent._create_pattern() / _PatternAgentAdapter`
  - 测试：`core/tests/unit/test_harness/test_coordination/test_hierarchical_delegation.py`
  - 契约保护测试：`core/tests/unit/test_harness/test_coordination/test_pattern_contract.py`
- ConvergenceDetector 接入：
  - 代码入口：`core/harness/execution/langgraph/graphs/multi_agent.py: _evaluate_convergence()`
  - 代码入口：`core/harness/coordination/detector/convergence.py: create_detector()`
  - 测试：`core/tests/unit/test_harness/test_convergence/test_langgraph_multi_agent_convergence.py`

---

## 修复优先级（已更新 Phase 7）

| 优先级 | 修复 | 状态 | 影响 |
| -------- | ------ | ------ | ------ |
| P0 ✅ | SkillRegistry.seed_data() 创建真实实例 | ✅ 已完成 | SkillExecutor 能找到 Skill |
| P0 ✅ | SkillManager.create_skill() → SkillRegistry 桥接 | ✅ 已完成 | CRUD 创建的 Skill 可执行 |
| P0 ✅ | AgentManager.create_agent() → AgentRegistry 桥接 | ✅ 已完成 | CRUD 创建的 Agent 可执行 |
| P0 ✅ | server.py 缺失 import | ✅ 已完成 | 执行端点不再 NameError |
| P0 ✅ | 命名空间统一 ID=name | ✅ 已完成 | Manager 和 Registry 共享键空间 |
| P0 ✅ | Discovery → Registry 自动注册 | ✅ 已完成 | 发现的组件可执行 |
| P1 ✅ | SkillExecutor 注入 tools 到 SkillContext | ✅ 已完成 | Skill 执行时能访问 Tool |
| P1 ✅ | ReActLoop PRE/POST Bug + messages 修复 | ✅ 已完成 | Loop 能正确执行 |
| P1 ✅ | LLM Adapter 注入管道 | ✅ 已完成 | Skill/Agent 能获取 model |
| P1 ✅ | LangGraph TypedDict 迁移 + import 修复 | ✅ 已完成 | StateGraph 能正确构建 |
| P1 ✅ | AgentState 重名解决 | ✅ 已完成 | 消除 state.py vs reason_node.py 命名冲突 |
| P1 ✅ | RAGAgent import + 属性名修复 | ✅ 已完成 | RAGAgent 能运行 |
| P2 ✅ | Agent Loop 委托 | ✅ 已完成 | ReActAgent/PlanExecuteAgent 委托 Loop；ConversationalAgent 保留 override（合理） |
| P2 ✅ | HeartbeatMonitor 启动 | ✅ 已完成 | _monitor_loop 通过 asyncio.ensure_future 启动 |
| P2 ✅ | PlanExecuteLoop._execute() 完整实现 | ✅ 已完成 | tool→skill→model 三层执行 |
| P2 ✅ | Agent 类型映射 | ✅ 已完成 | plan→PlanExecuteAgent, tool→ReActAgent, rag→RAGAgent |
| P2 ⏳ | 统一状态类型（AgentLifecycleState vs LoopState） | 待做 | 命名冲突已解决但职责仍分离 |
| P3 ✅ | Coordination 模式接入 MultiAgent | ✅ 已完成 | 6 种模式全部接入 MultiAgent.execute() |
| Phase 8 ✅ | SkillManager.execute_skill() 调用 SkillExecutor | ✅ 已完成 | 执行审计完整 |
| Phase 8 ✅ | 删除死代码接口（IAdapter/IRouter/IContext） | ✅ 已完成 | 3 个无用接口文件已删除 |
| Phase 8 ✅ | PermissionManager 接入执行路径 | ✅ 已完成 | agent/skill endpoint 均检查权限 |
| Phase 8 ✅ | Skill Fork Mode 实现 | ✅ 已完成 | _execute_fork 通过子 Agent 执行 |
| Phase 8 ✅ | Agent 版本管理 API | ✅ 已完成 | create/get/rollback 端点均可用 |
| Phase 8 ✅ | HITL Approval 接入 Hook 系统 | ✅ 已完成 | ApprovalManager 注册到 ReActLoop，PRE_TOOL_USE 触发审批 |

### Phase 9 新增模块

| 模块 | 说明 | 代码位置 | 文档位置 |
| ------ | ------ | --------- | --------- |
| `kernel/` | 核心执行契约（ExecutionRequest/ExecutionResult） | `core/harness/kernel/types.py` | `docs/design/kernel_orchestrator/` |
| `syscalls/` | 系统调用层（LLM/Tool/Skill 调用） | `core/harness/syscalls/` | `docs/design/kernel_orchestrator/02-syscalls-and-gates.md` |
| `engines/` | 执行引擎抽象 | `core/harness/execution/engines/` | `docs/design/kernel_orchestrator/03-engines-and-routing.md` |
| `gates/` | 门控系统（Context/Policy/Resilience/Trace） | `core/harness/infrastructure/gates/` | `docs/design/kernel_orchestrator/02-syscalls-and-gates.md` |
| `orchestration/` | 编排器（生成执行计划） | `core/orchestration/orchestrator.py` | 规划中 |
| `learning/` | 学习工件系统（版本化、可追溯） | `core/learning/` | 规划中 |
| `assembly/` | 组装器（Context/Prompt） | `core/harness/assembly/` | 规划中 |

---

### Phase 10 新增模块（评估/证据/回归/策略）

| 模块 | 说明 | 代码位置 | 文档位置 |
| ------ | ------ | --------- | --------- |
| `apps/evaluation/` | 自动评估与回归门控（evidence_pack/diff、tag_assertions、policy；F2 自 harness 迁入） | `core/apps/evaluation/` | `docs/design/evaluation/auto-eval-and-regression.md` |
| `learning_artifacts` 扩展 | 新增 artifacts kind（evidence_pack/evidence_diff/evaluation_policy） | `core/learning/types.py` | 同上 |
| project policy | 项目级策略与继承覆盖（project ⊕ system/default） | `core/server.py` | 同上 |

## 增量对账 2026-11-15 → 2026-11-30

> 不重写 Phase 7–10 历史表；只补此后已合入且易被文档漏掉的子系统。

| 子系统 | 状态 | 说明 | 证据 |
| -------- | ------ | ------ | ------ |
| `apps/digital_human` | ✅ | 实现在 `core/apps/digital_human/service/`（~38 模块）；`XIAOZHU.md` 同树；**F2-12** 已删 harness 残渣 | `platform/registry/apps.yaml`；`core/apps/digital_human/`；PR #1085/#1086 |
| `evo_compute` | ✅ | 受控演化离线/加深切片经 CoreFacade；genome apply=HUMAN_GATE；非 E5/certified | `core/harness/evo_compute/`；根 contract clause-sync 2026-11-25..30 |
| L3/L4/L7 只读探针 | ✅ | persona/factory 白名单对照 + context/memory 回执对照；经 CoreFacade；不写 ControlProfile | `core_facade.probe_*` / `probe_l7_context_memory_receipt_compare` |
| CoreFacade | ✅ | platform→core **As-Is 唯一门面**（非 To-Be） | `core/api/core_facade.py` |
| LLM 适配 | ✅ | 生产路径 `InfraLLMAdapter`→infra；`core/adapters/llm` 仅 base/mock/scripted | `harness/infrastructure/infra_llm_adapter.py`；`ls core/adapters/llm` |
| MCP 传输 | ✅ | Client 支持 SSE/HTTP/**stdio**（`StdioHandler.spawn`）；prod 默认拒 stdio 除非 `prod_allowed` | `apps/mcp/client.py` / `protocol.py` / `runtime.py` |
| LangChain 目录 | ⚠️ | 旧文档常写 `infrastructure/langchain/` — **目录已不存在**；勿再当 As-Is 路径 | `test ! -d core/harness/infrastructure/langchain` |
| 对外 API 面 | ✅ | 平台产品面为 **REST**；core 无产品级 gRPC 服务 | 跨层 contract 2026-11-14 诚实对齐；`architecture/index` 已去 gRPC |

### 文档保真度（2026-11-30 重扫）

全表：[`DOC_FIDELITY_AUDIT_2026-11-30.md`](./DOC_FIDELITY_AUDIT_2026-11-30.md)。摘要：

| 文档 | 保真度 | 主要问题 |
| ------ | -------- | --------- |
| `skills/architecture.md` | ✅ 中 | 进化引擎仍非 As-Is |
| `skills/lifecycle.md` | 📝 已归档 | CAPTURED/FIX/DERIVED 未实现；L1 → `_archive/skills/lifecycle.md` + stub |
| `agents/architecture.md` | ✅ 中 | Loop 驱动仍准 |
| `apps/index.md` | 🩹 | 本轮补 digital_human/fde/eval 等目录 |
| `adapters/llm.md` | 🩹 | 本轮改为 InfraLLMAdapter 叙事 |
| `architecture/index.md` | 🩹 | 本轮重绘 As-Is 大图（去 gRPC / 纠正适配层） |
| `harness/*` | ✅ 中 | 勿再引用已删除的 `infrastructure/langchain/` |
| `design/kernel_orchestrator/` | ✅ 高 | 与 kernel/syscalls/gates 对应 |
| `design/evaluation/auto-eval-and-regression.md` | ✅ 高 | As-Is 证据文 |

---

## Q1–Q7 质变证据骨架（Harness×infra×Managed Agents）

> **规划对照锚点**（非宣称已达标）。规划正文：`docs/architecture/plans/harness-os-infra-managed-agents.md` v1.6；A0 纪要：`…-a0-review.md`（已批准，2026-11-30，朱向群）。  
> 已结 min/F2 kickoff 收据（332）：`docs/archive/harness-os-infra-kickoffs-2026-12/`（非 As-Is）。  
> 每行随 Phase 推进补「证据」列；状态取值：`未开始` / `部分`（须四要素）/ `达标`。

| ID | 质变维 | 状态 | 主要 Phase | 证据（路径 / 命令 / 测试） |
| ---- | -------- | :----: | :----------: | --------------------------- |
| Q1 | 失败与运维（cattle / resume_session） | 部分 | B, E | B0 + `resume_session`；E3；**E2** file + redis；**redis-force-min**；**local-redis-min**；**redis-cluster-min**；**redis-replica-min**（本机 3 主+3 副本；`test_q1_redis_replica_min.py` + `ops_q1_redis_replica_check.sh`）。跨机生产 Cluster / 企业 HA 仍非本切片 |
| Q2 | 失败域三分（hand≠brain） | 部分 | C, G | C：`sandbox_dead`；**G 归因**；**Q2-kill-hand / kill-remote / ssh-pkill**；**G-panel-min** API + **G-panel-ui-min**；**local-real-host-min**；**ci-host-min**（ubuntu-latest 当真主机：`test_q2_ci_host_min.py` + `ops_q2_ci_host_check.sh` + `.github/workflows/q2-ci-host.yml`；`AIPLAT_Q2_CI_HOST=1`）。**专用自托管物理机仍待** |
| Q3 | 层边界（Exec→infra；守卫含 CLI/`os_sandbox`） | 部分 | A, C, F | C1+C5②；**C5①**；**F1**；**F2-1..177**；**F3**；**F4-min** + debt/exempt + **§91f**；**F5 keep-observe** + **`check_f1_harness_residual` / §91h**；**F5 mid-season**；**F5-remeasure-q7-cbh**；**f1-unlisted-gate-min**（pytest `unlisted_hits==0`；`test_q3_f1_unlisted_gate_min.py`）；**F5-remeasure-q6-erm**（Q6-erm 后余量再计量 unlisted=0）；**非整季退出**（season_day≪90） |
| Q4 | 上下文真相（Session 事件面） | 达标 | B | ①–④：`get_events` 切片 + B3 压缩不删 log + HITL/graph resume + B0/B-Hard（`test_session_b_hard.py`）；B6 `check_session_progress_bypass`；mw/mp/mh+**dual-home-min**；default-path 至 kickoff **320**（wiki import/convert/batch/clean/seed/backfill/active-synthesis）。**物理双机 / 生产 Cluster 仍非验收硬条件**（同机 dual-home 已覆盖） |
| Q5 | 安全结构 | 部分 | D-min → D-vault | **D-min** + **D-vault-1..6**（含 forwarder-min + daemon-min + **TLS-min** 本机自签名 HTTPS；`test_egress_forwarder_tls_d_vault6.py`）。生产 HA / 企业 CA 仍非本切片 → 暂不标「达标」 |
| Q6 | 供给与成本（lazy provision / 远程 hand / TTFT） | 部分 | C | **remote_stub** + lazy；TTFT 文件回执 + **APM JSONL/EventBus**；**dual-host-ttft-min**；§91g；get_exec_backend→infra；**exec_drivers 已删**；**production-remote-hand-min**；**forbid-embedded-override-min**；**production-handle-not-embedded-min**（显式 `backend=embedded` 仍改远程；`test_q6_production_handle_not_embedded_min.py`）；**diag-hosts-ui-min**；**exec-remap-markers-min**（`requested_backend`/`remapped_from_local` 写+读面；`test_q6_exec_remap_markers_min.py`）。远程 hand 物理双机生产化仍非本切片 |
| Q7 | 扩展形态（独立子 session 金路径） | 部分 | C, E | **E3** + resume-surface + coordinator-fixture + **multi-child** + diag-edges + **diag-ui** + **gold-gate-min** + **coord-prod-gate** + **dual-brain-host-min**（spawn 边 stamp `host_id`；`list_brain_hosts`；双 HOST 同父仍过金路径；`test_q7_dual_brain_host_min.py`）；**resume-brain-hosts-min**（`resume_session` 附着 `_brain_hosts`；`test_q7_resume_brain_hosts_min.py`）；**diag-hosts-ui-min**（edges UI 展示 `brain_hosts`/`host_id`）；**coord-brain-hosts-min**（`SubagentResult.brain_hosts`/`host_id`；`test_q7_coord_brain_hosts_min.py`）；**shared-no-brain-hosts-min**（shared 路径 `brain_hosts=[]` 且不 assert；`test_q7_shared_no_brain_hosts_min.py`）；**parallel-host-ids-min**（`execute_parallel(host_ids=…)` 透传多 brain；`test_q7_parallel_host_ids_min.py`）；**sequential-host-ids-min**（`execute_sequential(host_ids=…)`；`test_q7_sequential_host_ids_min.py`）。物理双机进程编排仍待；暂不标达标 |

### 残差冻结（2026-12-04）

> **性质**：治理停刀记录；**不是**新 Phase 完成、**不是** Q 达标宣称。  
> **对照**：规划正文 `harness-os-infra-managed-agents.md` §9 `1.6+residual-freeze`。

本机 / CI 可验收的 min 面已饱和。下列「部分」行 **禁止**再以同构 kickoff（再加一层本机探针 / UI 文案）冒充向「达标」推进；解冻条件未满足前，默认 **不新开** 对应 Q 的程序切片。

| ID | blocked on（解冻条件） | 冻结期内允许 |
| ---- | ---------------------- | ------------ |
| Q1 | **跨机生产 Redis Cluster / 企业 HA** 可测 | 修回归；不新开本机 replica 变体 |
| Q2 | **专用自托管物理机** 当真主机可测 | 修 `ci-host` 回归；不新开 CI runner 变体冒充物理机 |
| Q3 | **季窗**：起算 2026-11-30，`season_day≥90` 且 F1 unlisted 连续两季为 0 | F5 中季再计量；不宣称退出 |
| Q4 | —（已达标） | 回归维护 |
| Q5 | **生产 HA / 企业 CA**（非本机自签名） | 修 D-vault 回归；不把自签名 TLS 写成达标 |
| Q6 | **远程 hand 物理双机生产化** | 修 remap / forbid-embedded 回归 |
| Q7 | **物理双机进程编排** | 修 host_ids / gold-path 回归 |

**并行停点（进化系统，非本表列）**：EV20 P-prog-1…3 + EV04 P4-min + P4-bridge-min 已合入；**`production_eval_bridged` 恒 false**；等非作者签 **P4 Gate** 前不翻该旗、不宣称 Gate / certified / E5。证据：`docs/standards/evolution-system/v1.0/CHANGELOG.md` `1.0.0+freeze1`。

**A0-6 / M2 双签（2026-12-01）**：纪要 [`harness-os-infra-m2-a06-capabilities-review.md`](../../docs/architecture/plans/harness-os-infra-m2-a06-capabilities-review.md)。CAPABILITIES Owner + 模块 Owner（朱向群双签）。**不**因此宣称 Q1–Q7 达标。

**已升级 CAPABILITIES（M2 双签）**：

| 族 | 符号（摘要） | 路径锚点 |
| ---- | ------------ | -------- |
| Session / Q4 / Q7 | `emit_session_event` · `get_events` · `resume_session` · `SessionEvent` · `classify_session_stall` · `stall_domain_for_error` · `spawn_child_session` · `record_child_summary` · `q7_gold_path_satisfied` · `child_session_resume_view` · `get_session_edges_diag` | `session_events.py` / `core_facade` |
| Exec / Q2 / Q6 | `ensure_exec_handle` · `execute_via_handle` · `wrap_os_sandbox_cmd` · `run_docker_cli` · `kill_exec_hand` · `kill_hand` · `spawn_hand` · `session_ttft_markers` · `get_session_ttft_markers` … | `exec_adapter.py` / `infra/exec` / `core_facade` |
| Lease / Q1 | `acquire_session_writer` · `release_session_writer` · `renew_session_writer` · `lease_backend` · `SessionWriterConflict` | `session_lease.py` |
| G | `attribute_failure` · `aggregate_failure_domains` · `get_failure_domain_aggregate` | `failure_attribution.py` / `core_facade` |
| D-min / D-vault | `strip_credential_env` · `SecretRef` · `classify_egress` · `start_egress_forwarder_min` · `ensure_self_signed_pair` … | `credential_isolation` / `infra/secrets` |

**仍为内部符号（非产品宣称；registry/auto_sync 登记 ≠ 升级）**：

| 符号 | 路径 | 说明 |
| ------ | ------ | ------ |
| `build_os_sandbox_cmd` / `sandbox_env_ready` | `aiPlat-infra/infra/exec/os_sandbox.py` | 构造辅助；生产入口为 `wrap_os_sandbox_cmd` |
| `create_exec_manager` / `ExecHandle` | `aiPlat-infra/infra/exec/` | infra 类型面；Harness 经 Adapter 消费 |
| `wire_secret_resolver` / `find_plaintext_secret_args` | `secret_handle_bridge.py` | bridge 接线辅助 |

---

## Q1–Q7 质变证据骨架（副本指针）

> **勿再维护本表**。权威行见上方同名「Q1–Q7 质变证据骨架」表（含证据列）。  
> A0 纪要：[`harness-os-infra-managed-agents-a0-review.md`](../../docs/architecture/plans/harness-os-infra-managed-agents-a0-review.md)。
