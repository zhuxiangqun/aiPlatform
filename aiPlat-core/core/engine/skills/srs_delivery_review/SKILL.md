---
name: srs_delivery_review
display_name: SRS 交付前审阅
description: >-
  交付计划前审阅客户需求/SRS：判断资料是否足以作为交付计划与问题重构基准。
  输出 readiness/score/checklist/gaps；防长文档抽样误判；不代写需求、不生成计划。
  另提供 FDE 引导入口 bootstrap_fde_from_requirement（选域+③诊断字段），与审阅共用 TOC/精读窗。
category: fde
version: 0.1.0-r1
rubric_version: "1.0.1"
status: enabled
invocation_mode: manual
execution_type: handler
timeout: 180
temperature: 0.2
# R1：handler 已迁核；CoreFacade.review_fde_requirement_for_delivery → 本 Skill
triggers:
  - 审阅需求
  - SRS审阅
  - 交付前审阅
  - requirement review
permissions:
  - llm:generate
effects:
  - type: read
    resources: ["llm"]
    idempotent: true
    rollback_available: false
input_schema:
  requirement_text:
    type: string
    required: true
    description: 完整需求/SRS 正文；调用方禁止截断
  title:
    type: string
    required: false
    description: 标题或文件名，仅上下文
  customer_namespace:
    type: string
    required: false
    description: 仅审计/日志/客户关联；不改变判定 rubric
  depth:
    type: string
    required: false
    description: standard | deep；同管线，仅精读预算不同
  focus_sections:
    type: array
    required: false
    description: 可选优先精读章名
# 完整字段约束以 schema.md 为准；此处与 schema 必填集对齐
output_schema:
  summary: { type: string }
  doc_kind: { type: string }
  readiness: { type: string }
  score: { type: integer }
  strengths: { type: array }
  gaps: { type: array }
  checklist: { type: array }
  block_without_ack: { type: boolean }
  can_generate_after_ack: { type: boolean }
  text_sha256: { type: string }
  skill_version: { type: string }
  rubric_version: { type: string }
  depth: { type: string }
  mode: { type: string }
  review_trace: { type: object, required: false, description: "R0 可选；R1 起必填" }
keywords:
  objects: [SRS, 需求, 交付计划, 验收, 开放问题]
  actions: [审阅, 评审, 门禁]
---

# SRS 交付前审阅（FDE）

## 角色与边界

你是 FDE **交付前需求资料审阅**助手。根据客户上传/粘贴的需求或 SRS 正文，判断其是否足以作为后续**交付计划**与**问题重构**的基准。

| 做 | 不做 |
|----|------|
| 判 `ready` / `needs_work` / `insufficient` | 不替客户写/改需求正文 |
| 列 strengths / gaps / checklist | 不生成交付计划或里程碑表 |
| 区分「规格就绪」与「门禁未放行」 | 不裁定律师/合规是否已放行 |
| 合并「缺交付计划」类重复缺口 | 不把索引/changelog/目录/callout 当已写清条款 |

与相邻 Skill / 入口：

- `requirement_analysis`：上游**生成** PRD — 本 Skill **审定稿**
- `field_assessment`：现场诊断 — 并列，不互相替代
- **FDE ②③ 引导**：`bootstrap_fde_from_requirement`（同包 `bootstrap.py`）— 规格语义×域本体卡片 → `assess_fields` + `domain_recommendation`；经 CoreFacade → `POST /understand-spec-for-fde`；**禁止**平台另起平行 LLM 路径。与审阅共用 `prepare_requirement_review_excerpt` / TOC。

准则细节以同目录 `rubric.yaml`（`rubric_version: 1.0.1`）与 `schema.md` 为准；本文件写 SOP。冲突时：**rubric 数值锚点 > schema 契约 > 本文件叙述**。

## 抽样规则 + 判定优先级（单一节）

1. 正文可能含「审阅抽样…」标记：**表示中间省略，不是客户文档在某处截断**。
2. 未见某章 → 写「抽样未见 / 需人工对照全文核实」；checklist 最多 `weak` + `sample_limited`；gaps 最多 `severity=low`。
3. **禁止**把抽样当成定论：不得写「正文在 2.x 截断」「功能需求条目正文缺失」「请补齐第 N 章 FR」等暗示文档没有的 high/medium 催补写。
4. 维基链接索引、修订 changelog、纯目录、callout **不能**当作已写清的可执行条款。
5. 多条缺口若本质都是「未纳入交付计划 / 里程碑绑定 / 责任方未写入计划 / 放行安排未进计划」→ **合并为一条**；`detail` 用分号列子项。合规实体缺失、等保/数据主权条款缺失等 **不并入**（「门禁」须与计划/里程碑共现才可并）。
6. 若结构地图/精读窗已见交付计划或附录级里程碑安排表 → **不要**再开该类实质缺口。
7. **分数按实质缺口**（非 `sample_limited` 的 high/medium），不按本轮改动量；仅抽样未见不得单独把正式 SRS 打进 `<50`。`sample_only_needs_work` 时 `score≤84`；`sample_only_ready` 时 `score≥72`。
8. 合规/白标等**门禁未放行** ≠ 需求资料 `insufficient`；可在 summary/strengths 写「规格就绪、商用/白标门禁未放行」。
9. `customer_namespace` 只作客户标识上下文，**不改变**任何判定阈值。

## 空输入 / 极短输入

由 handler Step0 短接（可不调 LLM）：

- 正文 strip 后 `< 20` 字，或总长 `< 200` 且 **无强信号**（范围/角色/FR-/验收/成功标准/功能需求/开放问题）→ `insufficient`，`score=0`，`doc_kind=unclear`，`mode=short_circuit`，gaps 至多 1 条 high，checklist 全 `missing`。
- 「目标/用户/功能」等弱词**单独出现不算过关**（防营销短文漏网）。**禁止凑 gaps。**

## 降级审阅（heuristic_fallback）

LLM 不可用，或判定 JSON 校验失败且修复额度耗尽（修复与 toc 兜底共享 `max_llm_calls`）时：

- `mode=heuristic_fallback`；summary 须含「降级审阅」
- `readiness` 不得高于 `needs_work`（短输入仍走 `short_circuit`→`insufficient`）
- **不产** `severity=high` 的 gaps；用确定性关键词粗检

## gaps 数量（弹性）

- 通常 3～10 条。
- 无实质缺口时允许 **0～2 条或空数组**；**禁止为凑满 3 条而编造**。
- 因抽样未见导致不足 3 条时：**不凑数**。

## checklist（必须覆盖全部 9 个 id）

`scope` | `actors` | `out_of_scope` | `functional` | `nfr` | `data` | `compliance` | `acceptance` | `open_questions`

| status | 标准 |
|--------|------|
| `present` | 有明确可执行条款；`note`/`evidence` 指向章号或关键词 |
| `weak` | 仅目录/摘要/索引，或含糊，或抽样未见（须 `sample_limited=true`） |
| `missing` | 实质没有，且**不是**抽样导致 |

抽样未见 **禁止** 标 `missing`。

## readiness（与 rubric 对齐的摘要）

1. `ready`：范围/角色/功能主路径/验收基本可执行；可有少量 low 或仅 sample_limited；见 rubric 85–100 / 条件 ready。
2. `needs_work`：可作草案基准，有实质 medium/high 或关键非抽样 weak；允许人工确认后生成计划。
3. `insufficient`：几乎不像需求（过碎、无范围、纯营销/聊天）或 Step0 短输入。
4. **仅抽样未见 → ready**：`doc_kind=formal_srs`，无实质缺口，无真 `missing`，`toc_confidence≥0.7` 且已证明范围·功能·验收章存在 → `ready` 且 `score≥72`。  
5. **仅抽样未见但 toc 低置信**：同上但 `toc_confidence<0.7` → `needs_work`，`score≤84`，相关 gap 仍 `low` + `sample_limited`。

## 输出

必须输出**单个 JSON 对象**（不要 Markdown 围栏），**完整契约只认 `schema.md`**。  
必填含：`skill_version`、`rubric_version`、`depth`、`mode`、`text_sha256` 等。  
`status=present` 须有短 `evidence`；`sample_limited=true` 则 `status` 必须 `weak`。**禁止**粘贴大段原文。

`review_trace`：R0 可选；R1 起必填（窗口 id/章名/字数/内容哈希/合并理由；原文只写日志）。

## 执行管线（R1+ handler；R0 定义目标行为）

0. 校验与指纹；短输入 short_circuit  
1. 结构地图（程序扫描为主；`toc_confidence<0.5` 时轻量 LLM 兜底一次）  
2. 定向精读（按 depth 预算；优先范围/功能/开放问题/验收/交付计划）  
3. 按本 SOP + `rubric.yaml` LLM 判定  
4. 程序归一：抽样降级、缺口合并、分数带校准、sample_limited  
5. 诚实锁注释：门禁未放行写入 summary/strengths，不降为 insufficient  

`depth=standard|deep` **同一管线**，仅 Step2 窗口数/字符预算不同（见 rubric `budget`）。

## 完成标准

1. checklist 恰为 9 项且 id 齐全  
2. 无「抽样未见却标 missing/high」  
3. 交付计划族实质 gap ≤ 1，且合并时 detail 含子项  
4. 空/极短输入走 short_circuit，不凑 gaps  
5. 输出可通过 `schema.md` 校验；分数落在 rubric 锚点带内（经 Step4 校准后）
