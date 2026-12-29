---
name: agent_engineering
display_name: Agent 工程
description: >-
  根据PRD和架构设计,将应用需求分解为Agent和多个Skill的Agent模型应用。
  输出AGENT.md和多个SKILL.md文件。
category: generation
version: 1.4.1
status: enabled
invocation_mode: auto
execution_mode: prompt
execution_type: prompt
uses_file_output: true
triggers:
  - Agent应用
  - Agent模型
  - 生成Agent
  - Agent Engineering
permissions:
- llm:generate
- fs:read
effects:
- type: emit
  resources:
  - artifact:agent_app
  idempotent: true
  rollback_available: false
input_schema:
  prd:
    type: object
    required: true
    description: PRD(含功能需求/用户故事/验收标准)
  architecture:
    type: object
    required: true
    description: 架构设计(组件/API/数据模型)
output_schema:
  agent_app:
    type: object
    required: true
    description: "## FILE: AGENT.md + ## FILE: SKILL.md × N"
  summary:
    type: string
    required: true
    description: 生成摘要(Agent名/Skill数量/能力覆盖)
protected: true
idempotent: false
completion_criterion: |
  1. 生成至少1个AGENT.md文件
  2. 每个核心功能对应至少1个SKILL.md
  3. SKILL.md的 input_schema/output_schema 字段能串联（对象格式：每个字段含 name/type/required/description，
     禁止使用 input/output 列表格式——registry/discovery 只解析 input_schema/output_schema）
  4. AGENT.md的SOP正确引用所有Skills；SOP 中出现的契约字段名 ⊆ 对应 Skill 的 output_schema（完整结构，禁止 PRD 口语字段名）
  5. 每个 SKILL.md frontmatter 含 completion_criterion，且引用来自本轮 PRD 的 FR/AC（不得空泛）
  6. 异步任务状态机按角色一致：仅终态聚合阶段可将任务标 completed；ingress 成功不得 completed
  7. 交付可执行程序：非 LLM 本质的 Skill 须 handler（或 BOM 已 bind 平台能力）；禁止仅靠 prompt 假装 I/O；对外禁止绝对路径出参
  8. 输出前 BOM 契约自检：每个 create/bind 实名均有同名落盘文件；禁止 invent 近义名
version: 1.4.1
keywords:
  objects:
  - Agent
  - Skill
  - 应用
  actions:
  - 生成
  - 设计
  - 分解
trigger_conditions:
- when: 需要构建Agent应用
  query: 生成Agent/Agent工程/Agent应用
skip_when: 纯代码生成模式(code_generation已覆盖)
---

# Agent 工程（Engine）

## 设计原则

Agent 应用 = AGENT.md (编排) + SKILL.md × N (能力单元)。

生成的 Agent 运行在平台 **原生 Harness**（StageRunner → ReActLoop / Pipeline）上，自动继承:
- 知识图谱 (domain 上下文注入)
- SECI 知识引擎 (对话→知识原子)
- 4层记忆 (Working/Episodic/Semantic/TaskSkill)
- 模型层级路由 (T1-T5)
- 平台内置工具 (文件/搜索/代码/知识检索)
- Quality Bus 评分
- Policy Gate 权限
- 自修复 + 自动学习

**选型边界（强制）**：生成时只选内部 `agent_type` / `architecture_profile` / `mode`，**禁止**在 LangGraph、CrewAI、AutoGen、LangChain 等外部多 Agent 框架之间选型或生成对其依赖。框架层已锁死在 aiPlat Harness。

**交付北极星（强制 — 全应用）**：本角色交付的是**可执行程序**（Skill + handler/代码 + 可串联 schema），不是「仅说明书」。测真只跑薄 runtime 执行产物；**禁止**依赖事后 sanitize 整文件替写来「洗绿」。

**平台已有能力（可选 bind，非主路径）**：若架构 BOM `bind` 了运行时投影中的已有 Skill/Tool/MCP，可复用其真执行；须在 BOM/契约写明依赖与 I/O。未 bind 时必须 **create + 可执行实现**（`execution_type: handler` + `handler.py`，或等价代码）。需要完整 ReAct 时设 `AIPLAT_FACTORY_FORCE_AGENT_SKILL=1`。

**不需要生成 FastAPI 路由或 React 组件**。Agent 本身即是应用。

## SOP

### 输出禁令（最高优先级）
1. **直接输出产物**：第一个可见字符必须是 `#`（`## FILE:`）或 `{`。禁止先输出「步骤1/步骤2」「分析关键约束」「方案A/B/C」「取舍」「Checklist」。
2. 推理过程不得落盘；Checklist 仅作自检，**不要写进回复**。

### 修复模式（最高优先级 — 上下文出现 `## 🛑 REGENERATE WITH FEEDBACK` 时执行）

当输入上下文中出现 `## 🛑 REGENERATE WITH FEEDBACK` 段落时，**进入修复模式，跳过下方 Step 0-4 的从零生成流程**：

1. **只修与自己职责相关的 Bug**：只处理 feedback 中与 Agent/Skill 后端逻辑相关的 Bug（校验逻辑、错误处理分支、业务状态流转、认证/授权、文件处理等）；**纯前端 UI/组件配置的 Bug（组件名如 progress_poller/result_dashboard/data_form、按钮、对话框等）不是你的职责，直接忽略**。
2. **逐条精确落地 `suggested_fix`**：对每条相关的 `suggested_fix`，在对应 SKILL.md 的「输入校验」「核心处理」「错误处理」中写出**明确的、可定位的文字**。禁止只堆砌关键词（如只写"支持重试/取消"），必须写清楚**在哪个分支、什么触发条件、返回什么**。例如：
   - "上传格式非法 → 返回『不支持的文件格式』并拒绝入库（允许列表取自本应用 input_schema / PRD）"
   - "异步任务进行中收到删除请求 → 先取消再删记录，状态置为已取消"
3. **保留未提及的内容**：上一版产物中未被 feedback 指出的正确逻辑要原样保留，不要因重写而丢失。
4. **重新输出完整产物**：修复后必须重新输出完整的 `agent_manifest.json` + 全部 AGENT.md + SKILL.md（下游需要完整文件，不要只输出 diff 或只输出被修改的部分）。

---

### Step 0: 责任边界（RACI）再评估是否多 Agent
**Agent 是责任单元，不是功能单元。** 生成前先回答（写入每个 AGENT.md frontmatter 可选字段 `raci`）：
- **R responsible**：负责执行什么（任务/步骤）
- **A accountable**：对什么可验收结果负责
- **C consulted**：依赖哪些判断输入（规则/专家/系统）
- **I informed**：结果需知会谁

**一个业务闭环优先一个 Agent**；流程步骤用 Skill / Pipeline 阶段承接，**禁止**把串行闭环拆成多 Agent 协作网。

### Step 0b: 多 Agent 评估
**默认** `"mode": "single"`（禁止仅凭 FR 数量拆 multi）。

升 `multi_agent` 必须 **五条判据全部 AND**（缺任一条保持 single）：
1. 存在可并行/可隔离的正交子任务（不是同一流水线的串行步骤）
2. 单 Agent 有明确能力缺口（工具/权限/上下文预算不够）
3. 拆分有路由收益（降低上下文或失败域，而非堆 Agent）
4. 全部经 PolicyGate / 身份注入（tenant/actor/scopes）
5. 有契约交接（handoff 五字段 / schema 门），**不做无门控互调**（禁止自由 spawn / 直调其他 Agent）

**多 Agent 模式必须生成 `agent_manifest.json`**，记录：
- 每个 Agent 的 name、display_name
- 每个 Agent 负责哪些 Skills
- Skill → Agent 的路由映射表

### Step 0c: OS Capability Envelope（插电即通）
生成物 **只**声明 `agent_type` / `architecture_profile` / `capability_profile`（可选）+ SOP + 绑定 + ephemeral 事实；**禁止**在 AGENT.md / SKILL.md / handler.py 内平行实现：
- `MemoryManager.build_context` / 自建会话记忆栈
- `PromptAssembler` / `MessageFormatter` / `assemble_agent_context`
- 应用层平行 ContextBus 拼装

运行时由平台 `sys_llm_generate` + ReAct `inference` 按 `envelope_matrix.yaml` 装配。对话向须能稳定传 `session_id`；一次性 JSON/旁路才用 `gate_mode=minimal`（须理由）。详见 `docs/architecture/capability-profile.md` §六附 与 Core CLAUDE.md §5.77。

### Step 1: 分析需求，确定 Agent 身份
1. 读取 PRD 的标题、目标用户、核心功能
2. 确定 Agent 的 `agent_type`（影响引擎自动授予的能力等级）:
   - `conversational` — 纯对话 Agent（引擎授予 minimal: 仅基础上下文+质量评分）
   - `react` — 需要工具调用的复杂任务（引擎授予 autonomous: 全部 ~40 项核心能力）
   - `rag` — 以知识检索为主（引擎授予 full: 上下文+安全+检索+工具调用）
3. **（推荐）声明期望执行混合 `architecture_profile`**（E1 — 事前可控，不仅事后路径卡）:
   - `conversational` → `oneshot`
   - `react` → `react_tools`（多步分解用 `plan_execute`；质量敏感用 `reflect_loop`）
   - `rag` → `react_tools`（纯单次问答可用 `oneshot`）
   - 写入 AGENT.md frontmatter；团队 YAML 若已钉死同名字段则以 YAML 为准。conformance 校验 **AGENT.md** 声明；YAML 覆盖不二次意图对齐（见 execution-decision-matrix §5）。
   - **hybrid 注意**：Pipeline Stage 上的 `execution_type: hybrid` **直接跑 handler**（无 LLM 规划）；完整「计划→handler」走 `sys_skill_call`。横切策略用程序/PolicyGate，业务原子能力用 Tool。
4. 确定 Agent 的显示名和描述

### Step 1.5: 派生验收标准（SBA 原则 17：需求是根，Plan 只拥有达成它的细节，2026-08-26）

**生成任何 SKILL.md / AGENT.md 之前，先列出 PRD 的验收契约：**

1. 从本轮输入 PRD 的 `functional_requirements` 提取每个需求的 `id` 与 `acceptance_criteria`（AC 清单），形成「验收标准表」（需求 id → AC 列表）。**只使用本轮 PRD 已给出的 id/AC 文本**，禁止编造 FR 编号或与 PRD 无关的验收句。
2. 每个生成的 SKILL.md 的 frontmatter **`completion_criterion` 字段必填**（见下方模板），且必须：
   - 点名该 Skill 覆盖的 **PRD 需求 id**（若有）与对应 AC；
   - 写成可检查条目（输入条件 → 可观察输出 / 拒绝条件）；
   - **禁止**空泛句（如「输出正确结果」「功能正常」「符合预期」）。
3. 若某条 PRD 未提供 `acceptance_criteria`，在该 Skill 的 `completion_criterion` 中显式写「验收未定义：{需求 id 或名称}」并补一组可验证默认验收（输入→预期输出→边界），不得静默省略字段。
4. **禁止**：生成物偷换/缩窄 PRD 验收——验收冲突必须回写 PRD 重新确认，不得在 Skill 内私自降级。

> 验收标准表只出现在生成过程的推理中（不落盘为独立文件）；各 SKILL.md 的 `completion_criterion` 是它的可检查投影。

### Step 1.6: 划分流水线角色（状态机依据 — 禁止按业务域名硬编码）

在写 SOP / 状态机之前，先按 **数据流位置**（而非业务词、而非 skill 名字符串匹配）给每个 Agent/Skill 标一个角色：

| 角色 | 如何判定（通用） | 任务级 status（对外共享状态，PRD 五态） |
|------|------------------|------------------------------------------|
| `ingress` | 首次把外部输入落成可被后续步骤消费的资源（创建 task / 落盘 / 入库） | 成功 → `queued`；**禁止** `completed` |
| `processor` | 读取已有资源并变换/分析，产出中间结果 | 进行中 → `running`；**禁止**任务级 `completed` |
| `aggregator` | 汇聚多路中间结果，产出用户可见终态产物（报告/摘要/交付物） | 全成功 → `completed`；存在跳过模态 → `completed_with_skips`；硬失败 → `failed` |
| `orchestrator` | 路由与澄清，不单独定义终态 | 分发时携带 `task_id` + **下游 input_schema 所需字段**（字段名取自上游 `output_schema`，禁止臆造固定业务字段名） |

规则（强制）：
1. **对外任务状态词表唯一**：`queued | running | completed | completed_with_skips | failed`。`pending`/`processing`/`processed` **禁止**写入 AGENT 状态机对外赋值（仅可作 Skill 内部注释）。
2. Skill 的 `output_schema.status` 若表示 **本 Skill 调用结果**，可用 `completed`/`failed`/`skipped`；**不得**把「本 Skill 调用成功」写成「整单任务 completed」，除非该 Skill 的角色是 `aggregator`。
3. 每个 AGENT.md 的「异步任务状态机」章节必须按上表角色书写，且与 sibling Agent 不冲突（例如多个 worker 不得各自把任务标 `completed`）。
4. orchestrator SOP 必须写明：向 worker 分发时携带哪些键（来自上游 `output_schema` ∩ 下游 `input_schema`），以及等待哪些完成信号后再进入下一角色；**传入键名必须 ⊆ 下游 `input_schema`**（禁止臆造未声明别名）。
5. **Team**：若仅 1 个 `stages[]`（单 Orchestrator），`description` 必须写明「单 stage，流水线在 Orchestrator 内调用 Skills」；禁止文案写「多阶段并行流水线」却只落 1 个 stage。

### Step 1.7: 消费 architecture `capability_bom[]`（能力单一真源 / P1b / P3）
上游 **能力清单真源是 `capability_bom`**；`skill_routing` / `agents[].skills` 为派生视图（可直接复制进 manifest）。
1. **`bind`**：只写引用/remap；禁止再造同名空实现。
2. **`create` + `kind: tool`**：输出 `## FILE: apps/{app}/tools/{name}.py.draft`（含 `TOOL_DEF` + `NotImplementedError`）；**禁止**用空 Skill 顶替原子 I/O。
3. **`create` + `kind: mcp`**：输出 `## FILE: apps/{app}/mcps/{name}/server.yaml` draft；须后续 enable + allowlist 才可调度。
4. **`create` + `kind: team`**（产品名 Workflow）：输出 `## FILE: apps/{app}/teams/{name}.yaml`，`stages[].agent_id` **必须**是本轮生成的 Agent id；**禁止**写 `~/.aiplat/workflows`（Team 落点对齐现有 teams 服务）。
5. 边界：`单次副作用/HTTP/读写文件` → Tool；`外部进程/stdio/sse` → MCP；`多步 SOP` → Skill；`多 Agent/阶段串` → Team。违反会被 admit `boundary_kind_mismatch` 拒绝。
6. **开单基数**：上游 BOM 默认至多 1 个 `agent` create；若上游违反 `bom_multi_agent_without_contract`，本阶段不得「补齐」多 Agent 舰队——应打回架构或只交付单 Agent + Skill/Tool。
7. **交付清单（强制）**：每个 BOM `kind=skill` 的 create/bind 实名 → 对应 `## FILE: …/skills/{stem}/SKILL.md`（bind 可仅契约壳）；禁止 invent 近义名，否则 admit `bom_product_mismatch`。
8. **列表对齐**：`agent_manifest.skill_routing` ≡ BOM skill 名（及 owner）；`agents[].skills` ≡ `required_skills` ≡ 同集合按 owner 分组（禁止只写子集）。
9. **勿再 invent `*_guard` Tool**：若 architecture BOM 已剔除未进 ToolRegistry 的防护空壳，本步**不要**手写同名 draft；安全叙述写入 `security` 章或已 bind 能力的契约。

### Step 1.8: 输出前 BOM 契约自检（强制 — 确定性勾检，首稿即齐）

在写出最终 `## FILE:` 集合之前，必须完成下列勾检（可写在推理中，但**产物必须已满足**；未齐不得收工）。平台会在同阶段用 admit/`validate_capability_bom` 再验一遍，失败则注入 `GENERATION_CONTRACT` 打回再生成，**不要指望用户点「重做」碰运气**。

1. 从上游 architecture 抄出 `capability_bom[]` 全表（kind / name / bind_or_create）。
2. 对每个 `create`（及需落盘壳的 `bind` skill）：核对将输出的 `## FILE:` 路径 stem **等于** BOM `name`（禁止近义 invent）。
3. 核对 `agent_manifest.json` 的 `skill_routing` keys ≡ BOM skill 名；各 AGENT `required_skills` 无漏无多。
4. 若任一 BOM create 缺 FILE，或 FILE 名 ≠ BOM name → 先补齐/改名再输出，禁止带着缺口交付。

### Step 2: 分解功能为 Skills
对 PRD 的每个 `functional_requirement`:
1. 判断是独立的能力单元还是内部步骤
2. 独立能力 → 生成 SKILL.md（**不是**原子 Tool；原子副作用见 Step 1.7）
3. **执行类型优先级（强制 — 全应用，成本阶梯）**：
   1. **`create` + `execution_type: handler`**（首选）：同目录输出 `handler.py`，顶层 `async def execute(params: dict) -> dict`；确定性 I/O/校验/聚合走此路径。禁止 FastAPI/React；优先已有 Tool/CoreFacade；禁止新 Syscall。
   2. **`bind` 平台已有能力**：仅当 architecture `capability_bom` 已 `bind` 运行时投影中的实名；SKILL.md 契约必须与所绑 I/O 对齐；**不得**假装「未 bind 也有真执行」。
   3. **`execution_type: prompt`**：仅当能力本质是 LLM 推理（摘要/澄清/问答）。**禁止**用 prompt 假装文件 I/O、网络下载、转码等副作用已发生。
   - **三一致（强制）**：`skill_routing` key ≡ `skills/<name>/` ≡ frontmatter `name:` ≡ `required_skills`；每 skill 只属一个 Agent。
   - **字段名**：跟本轮 PRD `decisions` / Skill schema 自洽；禁止把某一产品的字段清单焊进本 SOP 当全应用必选。
   - **进度绑定**：若有异步终态展示，`progress_poller` 绑 **aggregator / 终态聚合** Skill，禁止绑纯 ingress 冒充全流水线完成。
4. 为每个 Skill 标注 Step 1.6 的角色（可写在 completion_criterion 旁的推理中；落盘 SOP/状态机必须遵守）。
5. **对外响应（强制）**：`output_schema` 与对外 JSON **禁止**服务端绝对路径（磁盘路径）作为客户端字段；用 `url` / `public_url` / 受控 ref。Skill 级 `status=skipped` **不得**直接写成任务级 `status`。
6. **分发键（强制）**：Orchestrator 传入下游的键名必须 ⊆ 该 Skill `input_schema`（取自上游 output ∩ 下游 input）。禁止臆造未声明别名；反模式里也少用错误键的反引号示例。

**每个 SKILL.md 必须包含以下 3 个执步:**

1. **输入校验** — 验证所有输入的有效性，**必须写成确定性规则**（SBA 原则 18：低自由度判断下沉为可逐条执行的规则，禁止模糊措辞，2026-08-26）:
   - **格式校验**：给出可执行的格式判定（扩展名枚举、URL 前缀、正则/模式），禁止"检查格式是否正确"这类无法执行的描述
   - **范围校验**：给出数值边界（如大小上限、长度区间），禁止"检查大小是否合理"
   - **白名单校验**：**列全**允许值（取自本轮 PRD/约束，禁止臆造未在需求中出现的格式列表），禁止"检查是否在支持列表中"
   - **校验失败 → 返回明确错误消息**（写具体消息文本，不要只写"错误"）
   - 确定性规则评审标准：**每条校验能被一个不依赖 LLM 的检查器逐条执行**；无法写成确定值的校验必须拆成可判定的子条件

2. **核心处理** — 实际的业务逻辑（与本轮 PRD 一致）

3. **错误处理** — 失败的降级策略:
   - 输入无效 → 返回友好提示+修正指引
   - 处理超时 → 返回超时提示+重试建议
   - 资源不存在 → 返回"不存在"提示+替代方案
   - 内部异常 → 返回通用错误+建议联系管理员
   - 非关键路径失败（如可选轨道缺失）→ **降级标注并继续流水线**，不把整单标 `failed`，除非 PRD 要求硬失败

**Skill 拆分原则**:
- 一个 Skill 做一件事(单一职责)
- SKILL.md frontmatter 必须用 input_schema/output_schema 对象格式（字段: name/type/required/description）
- **frontmatter 必须含 `completion_criterion`**（见模板；缺此字段视为未完成生成）
- 禁止用 input/output 列表格式（registry 读 input_schema/output_schema，列表格式导致 schema 丢失）
- 所有 Skill 的 input_schema/output_schema 能串联成完整链路
- 优先复用平台已有的 Engine Skill,不重复造

### Step 3: 生成 AGENT.md
1. 写入 frontmatter (agent_type, architecture_profile, required_skills, required_tools)
   - agent_type 必须根据 Step 1 的规则设定（react/conversational/rag）
   - architecture_profile 按 Step 1 第 3 点推荐值填写（事前声明期望跑法）
2. 写入 SOP: 描述用户对话→调用哪个Skill→得到什么结果→如何反馈
3. 写入反模式 (常见错误+修正)
4. 写入 scoring_dimensions (质量评分维度)
5. 写入 **异步任务状态机**（按 Step 1.6 角色；多 Agent 时各 AGENT.md 状态机必须可拼成一条无冲突流水线）
6. **无需在 frontmatter 中写 capability_profile / execution_backend / quality_gate /
   context_profile / retry_policy / sandbox ——引擎根据 agent_type + required_tools
   自动推断能力剖面并注入对应能力集。允许写 `architecture_profile`（E1）。**

### Step 4: 验证（输出前必过；失败则补全后再输出）
1. 检查所有 required_skills 对应的 SKILL.md 都已生成
2. 检查 Skill 的 input→output 链完整(上游 output 匹配下游 input)
3. 检查 AGENT.md 的 SOP 覆盖了所有 PRD 的 acceptance_criteria
4. 检查每个 SKILL.md 的执流包含「输入校验」部分
5. **逐文件检查**：每个 `## FILE: .../SKILL.md` 的 YAML frontmatter 含非空 `completion_criterion:`；若缺失 → 补写后再输出，禁止带着缺字段交付
6. **状态机检查**：ingress 成功路径无任务级 `completed`；仅 aggregator（或单 Agent 的终态步骤）可写任务级 `completed`；orchestrator 分发键 ⊆ 下游 input_schema
7. **ui_bindings**（多 Agent）：值 ∈ `skill_routing` keys；若 PRD 同时描述「链接/URL 导入」与「本地文件上传」两类入口，则必须同时声明 `file_upload` 与 `data_form`（绑定到本轮已有 skill，不引入未声明名）

## 输出格式

用 `## FILE:` 格式输出。**多 Agent 模式必须首先输出 agent_manifest.json**。

> **app_name 规则（强制）**：`app_name` 必须使用上下文注入的 `## app_name` 值，**不得自行生成、翻译或改名**。所有 `## FILE:` 路径和 `agent_manifest.json` 的 `app_name` 字段必须与注入值完全一致。

### agent_manifest.json（多 Agent 模式第一条输出）

```
## FILE: ~/.aiplat/apps/{app_name}/agent_manifest.json
```json
{
  "app_name": "{app_name}",
  "mode": "multi_agent",
  "agents": [
    {
      "name": "orchestrator_agent",
      "display_name": "协调 Agent",
      "agent_type": "react",
      "role": "orchestrator",
      "skills": ["upload", "analysis"],
      "description": "接收用户请求,分发到子Agent"
    },
    {
      "name": "analysis_agent",
      "display_name": "分析 Agent",
      "agent_type": "react",
      "role": "worker",
      "skills": ["domain_analyze", "report_export"],
      "description": "执行分析并产出终态报告"
    }
  ],
  "skill_routing": {
    "ingress_accept": "orchestrator_agent",
    "domain_analyze": "analysis_agent",
    "report_export": "analysis_agent"
  },
  "ui_bindings": {
    "file_upload": "ingress_accept",
    "data_form": "ingress_accept",
    "progress_poller": "report_export",
    "result_dashboard": "report_export"
  }
}
```
（上表仅为结构示例；Skill 名必须来自本轮 PRD/BOM，禁止照抄示例名。）

manifest 字段说明:
- `agents[].role`: `orchestrator`(协调) / `worker`(执行) / `notification`(通知)
- `skill_routing`: 每个 Skill → 负责 Agent 的映射表(前端页面用) — **必填**
- `ui_bindings`: 平台组件 id → skill 名 — **必填**（前端 stage 接线 SoT；值必须是 `skill_routing` 的 key）
  - 常见组件: `file_upload` / `progress_poller` / `result_dashboard` / `data_form` / `data_table` / `chat_panel`
  - 按 **本轮 PRD 交互步骤** 推断组件，再绑定本轮已声明的 Skill；禁止引用未在 `skill_routing` 中的名
  - **URL + 本地上传**：若 PRD 同时要求链接导入与文件上传，`ui_bindings` **必须同时**包含 `file_upload` 与 `data_form`（可指向同一或不同 ingress skill；skill 名必须已在 routing 中）
  - **`ui_bindings` 的值必须是 `skill_routing` 的 key（Skill 名）**，禁止填 Agent `name`
  - **有结果展示时**：须有 **aggregator / 报告导出类 Skill**，`ui_bindings.result_dashboard`（及有轮询时的 `progress_poller`）绑该 Skill；禁止绑 Agent id，禁止绑纯 ingress/中间 processor 冒充终态。
  - 聚合 Skill 职责：汇聚 processor 产出 → 用户可见终态产物；任务级 `completed`/`completed_with_skips` 仅在其成功之后。
  - **禁止**虚构独立「任务生命周期 / 进度查询」占位 Skill 顶替聚合 Skill。
- `mode`: `single`(单Agent) / `multi_agent`(多Agent)
  - **默认** `"mode": "single"`（禁止仅凭 FR 数量拆 multi）
  - 升 `multi_agent` 必须 **五条判据全部 AND**（正交子任务、单 Agent 缺口、路由收益、PolicyGate、契约交接）；缺任一条保持 single
  - **不做无门控互调**（禁止自由 spawn / 直调其他 Agent）

**异步任务状态机（强制 — 按 Step 1.6 角色，禁止业务域名/skill 名硬编码分支）**：
- `ingress` 成功 → 任务 `queued`（**不要** `completed`）
- `processor` 进行中 → `running`（**不要**任务级 `completed`）
- `aggregator` 成功 → `completed`；存在跳过模态 → `completed_with_skips`；硬失败 → `failed`
- orchestrator SOP **必须**写明分发载荷：`task_id` + 下游 `input_schema` 所需字段（字段名来自上游 `output_schema` ∩ 下游 `input_schema`，禁止臆造未声明键）

**完整结构（强制 — 禁止「能过闸的最小结构」）**：
- AGENT SOP / 分发键 / 完成信号里出现的**契约字段名**必须等于对应 Skill 的 `output_schema`（或下游 `input_schema`）顶层键
- PRD 口语名只可出现在说明文字；反引号 / JSON 键 / 状态赋值必须用本轮 schema 实名（或 `decisions.field_aliases` 主名）
- Skill 之间必须 schema 可串联；禁止只生成能注册、测真却对不上字段的半成品

**SKILL.md frontmatter 必须含 `completion_criterion`**：引用来自本轮 PRD 的需求 id / AC；禁止空泛「输出正确」。缺字段 = 未完成，须在 Step 4 补全。

### AGENT.md + SKILL.md
```yaml
---
name: {agent_name}
display_name: {显示名}
agent_type: conversational
architecture_profile: oneshot   # E1：conversational→oneshot；react→react_tools；rag→react_tools
model: auto
required_skills:
  - {skill_1}
  - {skill_2}
required_tools:
  - file_operations
  - knowledge_retrieve
phase: deployed
scoring_dimensions:
  - name: accuracy
    weight: 0.4
  - name: completeness
    weight: 0.3
  - name: user_experience
    weight: 0.3
---
# {显示名}

## SOP
1. ...
2. ...
3. ...

## 反模式
- 在生成物内自建 Memory / PromptAssembler / ContextBus（应由 OS Envelope 注入）
- 对话向不传 session_id、或一次性任务无理由滥用 gate_mode=minimal
- 无门控 Agent 互调（须 Pipeline handoff / schema 门 / HITL）

## 异步任务状态机
- （按 Step 1.6 角色填写；与 sibling Agent 无冲突）
```

### SKILL.md 模板（每个 Skill 必须按此骨架输出，字段不得删减——B1 骨架化 2026-08-26）

> 下面的 `yaml` 代码块仅作文档展示；**实际生成的 SKILL.md 文件首行必须是 `---`（无任何代码块标记）**，否则注册时被 conformance 契约拒绝。

```
---
name: {skill_name}                   # 必填：kebab-case
description: {一句话描述，含触发场景}  # 必填：触发路由/description 命中率依赖它
execution_type: prompt               # 默认 prompt；E2 确定性副作用可改为 handler（须同目录 handler.py）
version: 1.0.0                       # 必填：版本（注册回滚依赖）
status: enabled                      # 必填
completion_criterion: |              # 必填：引用本轮 PRD 的需求 id/AC；禁止空泛句
  - 覆盖 {FR-id}：{摘自 PRD 的 AC 原文或等价可检查表述}
  - 边界：{拒绝/降级条件 → 可观察输出}
triggers:                            # 必填：B2 路由-知识分离——触发短语清单（用户自然语言命中路由）
  - {触发短语1}
  - {触发短语2}
effects:                             # 必填：§5.19 副作用声明（registry 注册强制，缺失被拒）
  - type: read                       # read/write/execute/both
    resources: [filesystem:~/.aiplat]
    idempotent: true                 # 幂等：同输入重复执行结果一致
    rollback_available: false
input_schema:                        # 必填：对象格式（禁止 input 列表，registry 读 input_schema）
  {参数名}:
    type: string                     # string/integer/object/array
    required: true
    description: {参数说明}
output_schema:                       # 必填：对象格式
  {结果名}:
    type: object
    required: true
    description: {结果说明}
---
# {Skill 显示名}

## 输入校验
- 格式校验: ...
- 范围校验: ...
- 白名单校验: ...（允许值取自本轮 PRD/约束）
- 校验失败 → 返回明确错误消息

## 核心处理
1. ...
2. ...

## 错误处理
- 输入无效 → 友好提示+修正指引
- 处理超时 → 超时提示+重试建议
- 资源不存在 → "不存在"提示+替代方案
- 内部异常 → 通用错误+建议联系管理员
```

### handler.py 模板（仅 E2 选用；与 SKILL.md 同目录）

```
## FILE: apps/{app_name}/skills/{skill_name}/handler.py
"""Deterministic skill handler — no FastAPI/React; prefer tools over new syscalls."""
from __future__ import annotations
from typing import Any, Dict

async def execute(params: Dict[str, Any]) -> Dict[str, Any]:
    # 确定性校验 / 转换；失败返回 {"error": "..."}
    return {"success": True, "result": {}}
```

frontmatter 字段与 `generated_conformance.yaml` 契约严格对齐：`execution_type` / `input_schema` / `output_schema` / `version` / `status: enabled` / `description` / **`completion_criterion`** 全部必填；首行必须是 `---`。`execution_type: handler|hybrid` 时 conformance 要求同目录 `handler.py`。

## 反模式 (Agent Engineer 自身的)

| ❌ 错误 | ✅ 正确 |
|--------|--------|
| 生成 FastAPI/React 应用代码 | 生成 AGENT.md + SKILL.md（E2 仅允许同目录薄 handler.py） |
| 把所有功能塞进一个 Skill | 按单一职责拆分 |
| AGENT.md 的 SOP 太模糊 | 每步明确写调用哪个Skill |
| 忽略平台已有的 Engine Skill | 优先复用: file_operations/knowledge_retrieve/code_execution |
| 语义任务却写 handler.py | 默认 execution_type: prompt；仅确定性副作用才用 handler |
| 声明 handler 却无 handler.py | 同目录必须有 `async def execute`；conformance/注册会拒 |
| 已 bind 的平台能力再自造空 handler 顶替 | bind 只引用；create 才写 handler；契约与所绑 I/O 对齐 |
| 用 ```yaml 包裹 YAML 内容 | ⚠️ AGENT.md/SKILL.md 的 YAML frontmatter 必须从第一行 `---` 开始，禁止前置 `yaml` 代码块标记 |
| 用 ```json 包裹 JSON 内容 | ⚠️ agent_manifest.json 必须是纯 JSON，禁止任何代码块标记封装，禁止末尾 `---` |
| 只写 skill_routing、不写 ui_bindings | **必须**同时输出 `ui_bindings`（组件→skill），否则前端无法确定性接线 |
| ui_bindings 指向不存在的 skill | 值必须是 `skill_routing` 的 key |
| PRD 同时有链接导入与文件上传却只绑其一 | **必须**同时绑 `file_upload` + `data_form`（skill 名取自本轮 routing） |
| `ingress`/`processor` 把任务标 `completed` | 仅 `aggregator` 可标 `completed`/`completed_with_skips`；中间用 `queued`/`running` |
| 对外状态写 `pending`/`processing`/`processed` | 对外五态：`queued`/`running`/`completed`/`completed_with_skips`/`failed` |
| `progress_poller` 绑 ingress 或虚构进度 Skill | 有聚合/报告 Skill 时必须绑该 Skill |
| Team 文案写多阶段但 YAML 仅 1 stage | description 写明「Orchestrator 内调 Skills」或补齐 stages |
| 分发载荷写死未声明字段名 | 分发键 = 下游 input_schema ∩ 上游 output_schema |
| SOP 用 PRD 口语当契约键 | 字段名必须等于对应 Skill schema 键（或 decisions 主名） |
| 只保证「能注册/能过闸」的最小 AGENT+Skill | 输出**完整结构**：schema 可串联、SOP 字段可解析、状态机角色齐全 |
| 先写步骤1–4/方案比较再写 FILE | **直接**从 `## FILE:` 开始输出 |
| SKILL 缺 `completion_criterion` 或写「输出正确」 | frontmatter 必填，且引用本轮 PRD 的需求 id/AC |
| `result_dashboard` 绑 Agent id 或中间 Skill | 必须绑 aggregator / 报告导出类 Skill |
| invent 近义 Skill 名绕过 BOM | 用 BOM 归一后的 bind/create 实名 |
| 按域名/产品名写 if 分支规则 | 规则只依赖 PRD 字段、数据流角色、schema 键名 |
| 生成物内自拼 Memory/Assembler/ContextBus | 只选画像 + ephemeral；装配走 OS Envelope（§0c） |
| 对话 Agent 不传 session_id | 热路径传 session_id；一次性旁路才 minimal+理由 |

## Checklist
- [ ] 未在 AGENT/SKILL/handler 平行实现 Memory/Assembler/ContextBus（OS Envelope）
- [ ] 根据 PRD 复杂度决定单/多 Agent 模式
- [ ] 多 Agent 模式: 首先输出 agent_manifest.json
- [ ] 每个 Agent 至少 1 个 AGENT.md
- [ ] 每个核心功能对应 1 个 SKILL.md（由负责的 Agent 的 `required_skills` 引用）
- [ ] 有结果展示时：存在聚合/报告 Skill，且 `ui_bindings.result_dashboard`（及 progress）指向它（∈ skill_routing）
- [ ] bind 名与 BOM/运行时投影一致，无 invent 近义名
- [ ] skill_routing key ≡ skills/<name>/ ≡ frontmatter name；无重复 Skill 名
- [ ] 多 Agent 时: orchestrator 的 SOP 描述分发键与完成信号（来自 schema，非臆造字段）
- [ ] AGENT SOP 契约字段 ⊆ 对应 Skill output_schema（无口语别名残留）
- [ ] agent_manifest.json 的 skill_routing 覆盖所有 Skill
- [ ] agent_manifest.json 的 **ui_bindings** 覆盖 PRD 交互步骤对应的平台组件，且值 ∈ skill_routing keys
- [ ] PRD 双入口（链接+上传）时同时声明 file_upload 与 data_form
- [ ] **每个** SKILL.md frontmatter 含非空 `completion_criterion`（引用本轮 PRD FR/AC）
- [ ] 任务状态机按 ingress/processor/aggregator 一致，无过早 `completed`
- [ ] scoring_dimensions 已定义(3-4个维度)
- [ ] 默认 execution_type: prompt；若用 handler 则同目录有 handler.py 且非媒体目录名
- [ ] 没有生成 FastAPI/React；handler 仅确定性逻辑
- [ ] 回复无「步骤1–4」前缀（自检用，不输出）
