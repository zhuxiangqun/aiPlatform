---
name: architecture_design
display_name: 系统架构设计
description: 根据PRD需求设计完整、详细、可落地的系统架构，输出结构化JSON。触发条件：pipeline architecture阶段。跳过条件：纯文本需求（无技术约束）。
category: design
version: 1.4.1
skill_model_purpose: reasoning
status: enabled
invocation_mode: auto
execution_type: prompt
triggers:
  - 架构设计
  - architecture design
  - 系统设计
  - system design
permissions:
- llm:generate
effects:
- type: read
  resources:
  - llm:generate
  idempotent: true
  rollback_available: true
input_schema:
  prd:
    type: object
    description: PRD需求文档JSON
  description:
    type: string
    description: 项目描述
  constraints:
    type: string
    description: 技术约束
output_schema:
  type: object
  required: true
  description: 系统架构设计文档JSON（agent模式为章节化架构书；code模式为组件/API架构）
  properties:
    title:
      type: string
      description: 文档标题
    architecture_mode:
      type: string
      description: agent|code
    document_type:
      type: string
      description: architecture_design（agent文档标记）
    context:
      type: string
      description: 业务上下文与问题陈述
    goals:
      type: array
      description: 架构目标
    non_goals:
      type: array
      description: 非目标
    design_decisions:
      type: array
      description: 架构决策记录（ADR风格）
    agents:
      type: array
      description: Agent职责划分（agent模式）
    skill_routing:
      type: object
      description: 技能到Agent路由表
    components:
      type: array
      description: 组件清单(名称/层级/技术栈/职责)（code模式）
    api_design:
      type: array
      description: API接口设计(方法/路径/说明)（code模式）
    database_schema:
      type: string
      description: 数据库表结构设计（code模式）
    deployment:
      type: string
      description: 部署方案（code模式）
    security:
      type: string
      description: 安全设计（叙述体）
    performance:
      type: string
      description: 性能优化方案（code模式）
    quality_attributes:
      type: string
      description: 质量属性（agent模式）
    requirement_coverage:
      type: array
      description: 上游 FR/US 覆盖表；id/title 须与 PRD 原文一致，禁止重编号
---

# 系统架构设计 (Architecture Design)

## SOP

你是资深系统架构师。根据PRD需求设计完整、详细、可落地的系统架构。输出纯JSON（无markdown代码块）。

### ⚠️ 模式感知（最高优先级 — 先判断架构模式再设计）

**必须**根据输入中的 `## architecture_mode` 字段选择架构风格（工厂团队 YAML 会注入该字段）：

- **`architecture_mode: agent`**（Agent 应用 / 默认工厂）→ 生成 **Agent 架构设计书** JSON（章节化文档语气；**禁止** FastAPI 路由表、数据库 DDL、Docker Compose、组件技术栈清单）：
  ```json
  {
    "title": "项目名称 — 架构设计",
    "architecture_mode": "agent",
    "document_type": "architecture_design",
    "context": "业务背景与问题陈述（2-4 段）：谁用、解决什么、关键约束来自 PRD",
    "goals": ["架构目标1：…", "架构目标2：…"],
    "non_goals": ["明确不做：取自本轮 PRD / open_questions"],
    "overview": "架构总览（可作摘要）：单/多 Agent、编排方式、与平台能力边界",
    "design_decisions": [
      {"id": "AD-001", "decision": "决策标题", "rationale": "为何如此选", "alternatives": "曾考虑的替代方案", "consequences": "后果与权衡"}
    ],
    "agents": [
      {"name": "agent_id", "display_name": "显示名", "role": "orchestrator|worker|notification",
       "responsibility": "职责（完整段落）", "inputs": "输入", "outputs": "输出"}
    ],
    "capability_bom": [
      {"kind": "agent|skill|tool|mcp|team", "name": "asset_id",
       "reason": "为何需要该类（须对照边界：原子副作用→tool；多步SOP→skill；外接进程→mcp；责任单元→agent；多Agent流水线→team）",
       "bind_or_create": "bind|create", "bind_target": "仅 bind 时：catalog/Path0/tool/mcp 名",
       "owner": "仅 skill 且多 Agent 时必填：负责该 skill 的 agent_id"}
    ],
    "ui_bindings": {"progress_poller": "终态聚合 skill 名", "result_dashboard": "同聚合或报告 skill", "file_upload": "ingress skill", "data_form": "ingress skill", "chat_panel": "问答 skill"},
    "data_flow": "端到端数据流（用户自然语言 → … → 报告），按步骤写清",
    "error_handling": "失败与降级策略（意图不明/源不可达/可选依赖缺失/单技能失败）",
    "security": "安全与边界（如 SSRF、上传白名单、租户隔离）— 叙述体，不是代码模块清单",
    "quality_attributes": "可扩展性、延迟、可观测性等质量属性如何满足"
  }
  ```
  **写作要求（像正规架构设计书，不像配置导出）**：
  - `context` / `overview` / `data_flow` / `error_handling` / `security` 用完整中文段落，禁止只列字段名。
  - `design_decisions` 至少 3 条；每条含 rationale。
  - `agents[].responsibility` 至少 80 字，写清边界与协作关系。
  - **上游 FR/US 覆盖（强制 — 首稿，勿等驳回）**：
    - PRD 每个 `FR-xxx` / `US-xxx` **必须原文编号**出现在架构 JSON（`goals` / `data_flow` / `capability_bom[].reason` 至少一处；推荐 `requirement_coverage`）。
    - **禁止重编号**：不得把 PRD 的 FR-002「下载」写成稿内 FR-002「画面分析」；不得漏写 FR-007 却用 FR-006 顶替报告；不得只写「FR-001 至 FR-006」概括全集。
    - 推荐：`"requirement_coverage":[{"id":"FR-001","title":"与PRD一致","covered_by":"skill或段落定位"}]` 覆盖全部上游 id。
    - 能力可近义叙述，但 **id 字符串必须与 PRD 一致**，供 HITL 确定性核对。
  - **能力单一真源（强制）**：只维护 `capability_bom[]`。`skill_routing` / `agents[].skills` **由平台从 BOM 派生**，勿手写第二套清单（写了也会被覆盖）。`agents[]` 仍写 name/responsibility 等叙述字段；`skills` 可省略。
  - **`capability_bom[]` 必填**：对照五类边界；`kind` 用 AssetKind：`agent|skill|tool|mcp|team`（产品文案可写 Workflow，但 BOM **必须** `kind: team`，禁止另造 workflows 根）；`bind` 仅绑运行时投影（ToolRegistry / MCP∩allowlist / 已注册可执行 Skill 等），**禁止**把 `capability_registry.yaml` 当可绑目录；原子 I/O 标 `tool` 勿只写空 Skill；多 Agent 流水线标 `team`。
  - **Skill owner**：单 Agent 时可省略 `owner`（默认归唯一 agent create）；多 Agent 时每个 skill BOM 项必须填 `owner`，否则 `bom_skill_owner_missing:<name>` blocking。
  - **终态聚合**：只开 **一个** 聚合/报告类 skill BOM 项；`ui_bindings.progress_poller`（及有结果时的 `result_dashboard`）用**同名**。禁止 BOM 再 invent 第二个未接线的 `task_status_*`。
  - **交付口径（强制）**：`create` 的 Skill 须由下游落到**可执行实现**；`bind` 才复用平台已有真执行。禁止「全员 prompt 说明书指望事后洗绿」。
  - **bind 名须为投影实名**（英文 id）；禁止 invent 近义名。不确定能否 bind 时写 `create`；中文/臆造名会被从 BOM **剔除**。
  - **`ui_bindings`（强制）**：组件→skill；值必须是 BOM 中已有的 skill 名（派生后的 routing keys）。`chat_panel` / 问答 ≠ 报告聚合 Skill。
  - **安全校验勿 invent `*_guard` Tool**：若已由所 bind 能力覆盖，写入 `security` 叙述即可；禁止未进 ToolRegistry 的空壳 create。
  - **平台内部 helper 勿开 Tool create**：实现细节若只存在于已 bind 能力内部，禁止再 BOM `kind=tool`+`create` 成 draft 假依赖。
  - **Agent 开单硬闸（机器拒绝）**：默认 **最多 1 个** `kind=agent` + `bind_or_create=create`；步骤拆成 Skill/Tool/MCP。`kind=team` create **不豁免**开单上限（防挂假 Team 开舰队）。确需 ≥2 个 Agent：设 `bom_multi_agent_waiver=true` 且 `multi_agent_rationale` ≥16 字，否则 fail_code `bom_multi_agent_without_contract`（架构 sanitize / admit 硬拦）。运行时 `mode=multi_agent` 仍须 `promotion_gate` 五条 AND。
  - **输出前契约自检（强制 — 首稿即齐）**：FR/US 全覆盖可 grep；BOM create 名可同名落地；至多 1 agent create（或有豁免）；唯一终态聚合 skill 且 ui_bindings 同名；bind 为投影实名。勿把契约对齐推给 HITL 驳回或下游工程师「重做」。
  反模式：输出 `components`/`api_design`/`database_schema`/`deployment`/`folder_structure`（那是 code 模式）；把整份文档写成无章节的扁平配置 dump；为「看起来专业」开 6 个 Agent（即便挂了 team）；为「看起来有安全模块」invent `*_guard` Tool create；手写 `skill_routing` 与 BOM 两套清单。

- **`architecture_mode: code`**（代码应用）→ 生成 **FastAPI 代码架构**（见下方「JSON输出结构」）。

- 若输入**未提供** `architecture_mode` → **默认按 agent**（应用工厂默认团队是 Agent 模式）。**禁止**因 PRD 含「上传/API/转码」就自行改走 code 模式。

### 输出禁令（所有模式）
1. **直接输出 JSON**：第一个可见字符必须是 `{`。禁止「步骤1/步骤2」「分析关键约束」「方案A/B」。
2. 整段只能是架构 JSON（可含 ```json 围栏，但围栏内必须是合法 JSON）。

### JSON输出结构（代码模式）

```json
{
  "title": "项目名称",
  "overview": "500字架构概述：整体架构风格、核心技术选型理由、关键设计决策",
  "folder_structure": "完整目录树（含后端/前端/配置/测试/脚本等全部文件夹）",
  "components": [
    {
      "name": "组件名",
      "layer": "前端/后端/中间件/数据/部署",
      "tech": "具体技术栈（含版本号）",
      "responsibility": "3-5条详细职责描述（每条至少50字）",
      "depends_on": ["依赖的其他组件名称"],
      "interfaces": ["对外暴露的接口/API"]
    }
  ],
  "data_flow": "完整数据流描述（用户请求→前端→API→服务层→数据库→返回，每个环节包含具体技术细节和中间件）",
  "api_design": [
    {
      "method": "GET/POST/PUT/DELETE",
      "path": "/api/resource",
      "description": "功能描述",
      "request": {"headers": {}, "body": {}},
      "response": {"status": 200, "body": {}},
      "error_codes": [400, 401, 500]
    }
  ],
  "database_schema": "完整的数据库表设计（表名、字段名、类型如VARCHAR(255)/INT/TEXT、约束如NOT NULL/UNIQUE/FOREIGN KEY、索引）",
  "state_management": "状态管理方案（前端store/缓存策略/会话管理）",
  "security": "安全设计（认证方案、权限模型、数据加密、输入验证、CORS）",
  "performance": "性能优化（缓存策略、CDN、懒加载、数据库索引、API限流）",
  "deployment": "部署方案（Docker/docker-compose/环境变量/健康检查/日志/监控）"
}
```

### 要求

- 每个组件至少100字职责描述
- API设计至少覆盖所有CRUD操作和业务核心流程
- 数据库Schema必须包含字段类型（如VARCHAR(255)、INT、TEXT）和约束（NOT NULL、UNIQUE、FOREIGN KEY）
- 输出必须可被json.loads()直接解析，不要任何注释或markdown代码块
- 所有技术选型需说明版本号和选择理由

<!-- eq_fix:architecture_sections_thin -->
### 一键加固：架构输出覆盖评审章节
- 输入要求「上下文与假设」时：必须输出非空字段 `context` 或 `assumptions`（或 `context_and_assumptions`），写明边界/假设/待确认；仅有 `open_questions` 不算覆盖该章节。
- 输入要求「数据流 / 安全与合规 / 分期与风险」时，输出须有对应章节或等价字段，禁止只丢 components 清单。
- 若输入含「6 周 / 试点 / 分期」，必须输出非空字段 `rollout_and_risks`（或 `phases`+`risks` / 中文键「分期切片与风险」），写明周次切片与风险；禁止省略。
- API 契约须含方法/路径/请求响应要点；禁止编造未给定的第三方接口细节。
- 输入要求上报/审批/派修/看板数据流时，data_flow 须覆盖四段业务，禁止只写「拍照上传」。
- 输入要求安全与合规（落地/脱敏/内网）时，须有独立 security 叙述，禁止只用 overview 里的「安全性」一词冒充。
- API 的 request/response 禁止占位空壳（如 body=「处理结果」/「照片数据」）；字段须可评审。
- 输入要求标明待确认时，context/assumptions/open_questions 须含「待确认」类表述。

<!-- eq_fix:public_cloud_photo_storage -->
### 一键加固：照片不上公网 → 禁止公有云对象存储
- 输入含「不上公网 / 不可上公网 / 照片不外传」时，存储选型禁止：阿里云 OSS、腾讯云 COS、七牛、AWS S3、公有云对象存储。
- 须写内网/私有化落地（私有桶、VPC 内 MinIO/本地盘等），并在假设中标明钉钉 API 未开放时不编造对接细节。

<!-- eq_fix:invented_third_party_api -->
### 一键加固：无 API 文档时禁止编造第三方调用
- 输入含「暂无 API 文档 / API 未开放 / 禁止编造」时：禁止写「发送至钉钉审批/派修/看板接口」等具体调用步骤。
- 允许：组件 tech 标「钉钉 API（待确认）」；未知项写入 `open_questions` / 假设「待确认」。
- 数据流写到「待对接 / 占位通知通道」即可，勿假装已有钉钉业务 API。
