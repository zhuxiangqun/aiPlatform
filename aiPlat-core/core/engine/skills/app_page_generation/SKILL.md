---
name: app_page_generation
display_name: 应用页面生成
description: >-
  根据PRD和Agent的Skill清单,生成app_page.json页面布局协议。
  输出声明式组件配置,平台AppPage动态渲染。不生成原生代码。
category: generation
version: 1.1.0
skill_model_purpose: code_gen
status: enabled
invocation_mode: auto
execution_mode: prompt
execution_type: prompt
triggers:
  - 应用页面
  - 生成页面
  - app page
protected: true
idempotent: false
completion_criterion: |
  1. app_page.json包含所有PRD用户故事的交互
  2. 每个stage的component引用正确的平台组件
  3. 每个stage的skill引用真实的Agent Skill名
input_schema:
  prd:
    type: object
    required: true
    description: PRD(功能需求/用户故事)
  architecture:
    type: object
    required: false
    description: 架构设计(页面清单/组件类型)
  agent_app:
    type: object
    required: true
    description: 后端Agent的Skill清单
output_schema:
  app_page:
    type: object
    required: true
    description: app_page.json页面布局协议
keywords:
  objects:
  - 页面
  - app_page
  - 布局
  actions:
  - 生成
  - 设计
trigger_conditions:
- when: 需要生成应用页面
  query: 生成页面/app_page/app页面
effects:
  - type: read
    resources: ["pipeline_state:prd", "pipeline_state:agent_app"]
    idempotent: true
    rollback_available: false
skip_when: code_generation已处理代码模式
---

# 应用页面生成（Engine）

根据 PRD 和后端 Agent 的 Skill 清单，生成 `app_page.json`——声明式页面布局协议。

## 设计原则

生成的页面运行在平台的 `AppPage` 渲染器上，由预置组件库动态渲染:
- `file_upload` — 文件/图片上传
- `progress_poller` — 异步任务进度轮询
- `result_dashboard` — 多 section 结果展示
- `data_form` — 分步表单录入
- `data_table` — 表格列表
- `chat_panel` — 对话式交互

**不生成原生代码**。app_page.json 是协议，平台组件是渲染器。页面只对接 **本轮已生成的后端契约**（skill_routing / output_schema），不发明平台私有字段。

## 输出禁令
1. **直接输出**：第一个可见字符必须是 `{` 或 `#`（`## FILE:`）。禁止「步骤1–4」「方案比较」。
2. **异步（全应用）**：有处理中/轮询时必须有 `progress_poller`；`config.labels` 覆盖 PRD/`decisions.task_status_vocab` 中的对外态（至少含 queued/running/completed/failed；有跳过则含 completed_with_skips）；**skill 绑终态聚合 Skill**，禁止绑纯 ingress。
3. **安全展示**：`result_dashboard` sections **不得**把服务端绝对路径列为对外展示 key；用 `url` / `public_url` / 受控 ref。
4. **域约束**：若上下文出现「## PRD 域质量约束」或 PRD `decisions` 含垂类口径（如转写策略），结果区文案/sections **必须**与之对齐；**未出现则不要假设某一垂类字段清单**。

## 组件匹配规则

| PRD 交互关键词 | 组件 | 配置要点 |
|-------------|------|------|
| 上传/导入/拖拽文件 | `file_upload` | accept/max_size/label/hint（accept 取自本轮 PRD） |
| 处理中/等待/异步/轮询 | `progress_poller` | status_field/poll_ms/stages/labels |
| 查看/展示/报告/预览/结果 | `result_dashboard` | sections[{key,label,type}] |
| 填写/输入/提交/申请 | `data_form` | fields[{name,label,type,required}] |
| 列表/搜索/筛选/排序 | `data_table` | columns[{key,label,sortable}] |
| 对话/问答/咨询/聊天 | `chat_panel` | hint/custom_prompt |

### result_dashboard.sections.type（强制闭集 — 与平台 ResultDashboard 一致）

**禁止**自造 type（`gallery`/`json`/`card` 等）。测真 `stage.result_sections_ok` 会 FAIL；sanitize 会 remap。仅允许：

| type | 适用数据 |
|------|---------|
| `key_value` | 扁平对象；degraded/failed 友好提示 |
| `image_timeline` | 图片时间线（对外用 `url`/`public_url`，勿展磁盘绝对路径） |
| `timeline` | 时间点/区间 |
| `subtitle_timeline` | 带起止时间的文本片段 |
| `markdown` / `text_block` | 摘要字符串 |
| `table` | 对象数组 |
| `tag_cloud` | 字符串数组 |

**sections 的 key/label**：取自本轮报告/聚合 Skill 的 `output_schema`（或 PRD 声明的结果字段），禁止照抄某一产品的固定清单。

## Skill 引用与组件匹配（按 output 判断，不按名字）

`skill` 字段必须指向**其 output 满足该组件展示需求**的 Skill。**看 Skill 的 output，而不是名字**。

| 组件 | 应指向的 Skill（按 output 判断） | 反例（禁止） |
|------|------|------|
| `result_dashboard` | 输出可展示终态（`report`/`result`/`summary`/`metadata` 等）的聚合 Skill | 纯入库/下载 Skill |
| `progress_poller` | 输出任务 `status` 或与 result 相同的终态聚合 Skill | 与纯 ingress 同 skill 空转轮询 |
| `data_form` / `file_upload` | 本轮 ingress / 受理 Skill（∈ routing） | 编造未声明名 |

**结构示例（占位名，禁止照抄当业务真名）**：ingress → progress(聚合) → results(同一聚合)；`config.input` 只引用上游 stage 已产出且下游 schema 需要的键。

若 PRD 没有某类交互，则不要硬造对应 stage。

## 输出格式（结构模板 — 全应用）

用 `## FILE:` 输出 `app_page.json`。Skill 名、字段名、sections **必须**来自本轮 `## app_name` / ui_bindings / skill_routing / PRD，下表仅为骨架：

```json
{
  "app_name": "{app_name}",
  "app_title": "{PRD标题}",
  "project_id": "{project_id}",
  "mode": "wizard",
  "stages": [
    {
      "id": "ingress",
      "title": "提交",
      "skill": "{ingress_skill}",
      "component": "data_form",
      "config": {
        "fields": [
          {"name": "source_type", "label": "来源", "type": "select", "required": true,
           "options": [{"value": "url", "label": "链接"}, {"value": "upload", "label": "上传"}]}
        ],
        "submit_label": "开始"
      },
      "next_when": [
        {"when": {"source_type": "url"}, "next": "progress"},
        {"when": {"source_type": "upload"}, "next": "upload"}
      ]
    },
    {
      "id": "upload",
      "title": "上传",
      "skill": "{ingress_skill}",
      "component": "file_upload",
      "show_when": {"source_type": "upload"},
      "config": {"accept": "*/*", "max_size_mb": 100, "label": "选择文件"},
      "next": "progress"
    },
    {
      "id": "progress",
      "title": "处理中",
      "skill": "{aggregator_skill}",
      "component": "progress_poller",
      "config": {
        "status_field": "status",
        "poll_ms": 3000,
        "stages": ["queued", "running", "completed", "completed_with_skips", "failed"],
        "labels": {
          "queued": "排队中",
          "running": "处理中",
          "completed": "已完成",
          "completed_with_skips": "已完成（部分跳过）",
          "failed": "失败"
        },
        "input": {"task_id": "{{upload.task_id}}"}
      },
      "next": "results"
    },
    {
      "id": "results",
      "title": "结果",
      "skill": "{aggregator_skill}",
      "component": "result_dashboard",
      "config": {
        "sections": [
          {"key": "report", "label": "报告", "type": "key_value"}
        ],
        "input": {"task_id": "{{progress.task_id}}"}
      }
    }
  ],
  "side_chat": {"enabled": true, "hint": "有问题可以问我"}
}
```

## SOP

### 修复模式（最高优先级 — 上下文出现 `## 🛑 REGENERATE WITH FEEDBACK` 时执行）

当输入上下文中出现 `## 🛑 REGENERATE WITH FEEDBACK` 段落时，**进入修复模式，跳过下方 1-6 步的从零生成流程**：

1. **只修前端组件配置**：只处理 feedback 中与页面/组件/交互相关的 Bug（组件名如 progress_poller/result_dashboard/data_form/file_upload、按钮、对话框、提示、错误码展示等）；**后端 Agent/Skill 逻辑的 Bug（校验逻辑、认证、业务状态等）不是你的职责，直接忽略**。
2. **逐条精确落地 `suggested_fix`**：对每条相关的 `suggested_fix`，在对应 stage 的 `component` 和 `config` 中写出**精确的配置字段和值**。禁止只堆砌关键词（如只加"重试"字样），必须落到具体 config。例如：
   - "progress_poller 增加失败分支" → `"stages": [..., {"status": "failed", "label": "失败"}]` + `"error_display": {"show_code": true, "code_field": "error_code"}`
   - "result_dashboard 支持错误展示" → 在 result_dashboard 的 config 中增加 `"error_display": {"show_code": true}`
   - "data_form 支持暂停/取消" → `"actions": [{"type": "pause"}, {"type": "cancel"}]` + `"task_status": {"field": "status"}`
3. **保留未提及的 stage**：上一版中未被 feedback 指出的 stage 和正确配置要原样保留。
4. **重新输出完整 app_page.json**：修复后必须重新输出完整的 `app_page.json`（不要只输出 diff）。

---

1. 读 PRD 的用户故事和交互流程
2. 从 agent_app 的 agent_manifest.json 接线 Skill（禁止编造）：
   - **优先**用上下文 `## ui_bindings`：每个 stage 的 `component` 查表得到 `skill`（精确复制）。
   - 其次用 `## skill_routing` 的 keys；无 ui_bindings 时按步骤语义选一个 routing key。
   - **禁止**因「summary 里看不到」而把 `skill` 留空；有 routing/bindings 时每个 stage 必须填精确 key。
   - 仅当 agent_app **与** skill_routing 都缺失时，才允许 `skill: ""`（绝不编造）。
   - 引擎落库后会按 ui_bindings 确定性补全空 skill；你仍应首稿写对。
3. 确定页面模式(mode):
   - `wizard` — 多步骤(上传→处理→结果)
   - `dashboard` — 组件平铺(监控/总览)
   - `chat` — 纯对话
4. 为每个交互步骤选择正确的平台组件（组件 id 应与 ui_bindings 的 key 对齐）
5. 每个 stage 的 skill 优先来自 ui_bindings[component]
6. **双入口（完整结构，强制）**：若 PRD 同时要求「链接/URL」与「本地上传」，wizard **必须**含两个接入 stage，且**阶段级条件齐全**：
   - `data_form`（来源选择 + URL 字段 `show_when`）→ ui_bindings.data_form；字段名取自本轮 ingress schema
   - `file_upload` → ui_bindings.file_upload（可与 data_form 同 skill），且 **stage 级** `show_when`
   - `data_form` 必须带 `next_when`（url→progress；upload→upload 阶段）
   - 禁止线性写死 `next: upload` 却不声明跳过条件；禁止只生成一个 file_upload 丢掉链接入口。
7. **进度/结果 I/O（强制）**：`progress_poller` / `result_dashboard` 的 `config.input` 只引用上游已产出、且目标 Skill `input_schema` 需要的键（常见含 `task_id`；其余跟本轮契约）。进度 Skill **不得**与纯 ingress 相同。
8. 输出 `app_page.json`

## 输出格式

> **app_name / project_id 规则（强制）**：`app_name` 必须使用上下文注入的 `## app_name` 值，`project_id` 必须使用上下文注入的 `## project_id` 值，**不得自行生成、翻译或改名**。`app_title` 用 PRD 的中文标题。

```json
{
  "app_name": "{app_name}",
  "app_title": "{应用标题}",
  "project_id": "{project_id}",
  "mode": "wizard",
  "stages": [
    {
      "id": "step1",
      "title": "步骤标题",
      "skill": "对应Skill名",
      "component": "file_upload|progress_poller|result_dashboard|data_form|data_table|chat_panel",
      "config": { ... }
    }
  ],
  "side_chat": { "enabled": true, "hint": "随时问我问题" }
}
```

## 反模式

| ❌ 错误 | ✅ 正确 |
|--------|--------|
| 生成 React/TSX 代码 | 生成 app_page.json |
| stage 不设 skill 字段 | 每个 stage 明确引用 Agent Skill |
| 引用不存在的 Skill 名或名称不匹配 | **必须**从 ui_bindings[component] 或 skill_routing 精确复制 |
| 忽略 ui_bindings 自行猜 skill | 有 ui_bindings 时 **必须**按 component 查表 |
| 自行编造 Skill 名 | 只能用 agent_manifest.json 里声明的 skill 名 |
| 读不到 agent_app 时编造 skill 名 | `skill` 字段留空 `""` 并保留 stage，宁可缺失也绝不编造 |
| `result_dashboard` 指向下载类 Skill | 展示结果 → 指向输出 metadata/结果的 Skill；下载 → `data_form` + download_link 指向下载 Skill |
| 组件的 input 用 JSON body | 用 `"{{prev_stage.field}}"` 引用上游结果 |
| PRD 有 URL+上传却只有 file_upload stage | **必须**增加 data_form + `next_when` / stage `show_when` |
| `progress_poller` 与纯 ingress 同名 | 进度指向聚合/报告 Skill；`input` ⊆ 其 input_schema |
| 有来源选择却始终展示 URL 字段 | URL 字段加对应 `show_when` |
| 双入口却无阶段级跳转条件 | upload 加 `show_when` + source 加 `next_when` |
| 只靠运行时硬编码跳过 upload | 产物 JSON 必须自解释完整跳转（sanitize/测真会拦） |
| 结果区文案/sections 与 PRD decisions 矛盾 | 有域约束则对齐；无则按本轮 schema 字段，勿臆造垂类清单 |
| 先写步骤推理再写 JSON | **直接**输出 app_page.json |
