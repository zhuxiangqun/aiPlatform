# srs_delivery_review — 输出契约（R0 冻结）

机器可读 `schema.json` 见 R1。本文件为契约唯一叙述源；`SKILL.md` frontmatter 的 `output_schema` 须与此对齐。

`rubric_version` 对齐：`1.0.1`

## 顶层字段

| 字段 | 类型 | 必填 | 约束 |
|------|------|------|------|
| summary | string | 是 | ≤400；`heuristic_fallback` 时须含「降级审阅」 |
| doc_kind | enum | 是 | `formal_srs` \| `brief` \| `notes` \| `mixed` \| `unclear` |
| readiness | enum | 是 | `ready` \| `needs_work` \| `insufficient` |
| score | integer | 是 | 0–100；须与 readiness 校准一致（见 rubric） |
| strengths | string[] | 是 | ≤5 条，每条 ≤200 |
| gaps | object[] | 是 | ≤10；允许空；无实质缺口时勿凑满 3 |
| checklist | object[] | 是 | **恰 9 项**；id **唯一且恰好覆盖** 下列枚举全集 |
| block_without_ack | boolean | 是 | `readiness == insufficient` |
| can_generate_after_ack | boolean | 是 | 恒 `true` |
| text_sha256 | string | 是 | 原文 sha256 |
| skill_version | string | 是 | 如 `0.1.0-r0` |
| rubric_version | string | 是 | 如 `1.0.1` |
| depth | enum | 是 | `standard` \| `deep` |
| mode | enum | 是 | `llm` \| `heuristic_fallback` \| `short_circuit` |
| review_trace | object | R0 可选 / R1 起必填 | 脱敏摘要；禁止原文大段 |

### checklist id 全集（须唯一齐全）

`scope`, `actors`, `out_of_scope`, `functional`, `nfr`, `data`, `compliance`, `acceptance`, `open_questions`

R1 `schema.json` 建议用 `allOf` + 逐 id `contains`，并加自定义校验：

- 9 个 id 集合相等（无重复、无缺失）
- `if status == present` → `evidence` 必填（非空）
- `if sample_limited == true` → `status == weak`

## gap

| 字段 | 必填 | 约束 |
|------|------|------|
| id | 是 | ≤64 |
| severity | 是 | `high` \| `medium` \| `low` |
| title | 是 | ≤160 |
| detail | 是 | ≤600；合并缺口时用分号列子项 |
| suggestion | 是 | ≤400 |
| sample_limited | 否 | bool；为 true 时 severity 上限 low |
| evidence | 否 | ≤240；章号/短语/「抽样未见·章名」 |

## checklist_item

| 字段 | 必填 | 约束 |
|------|------|------|
| id | 是 | 见上列枚举 |
| label | 是 | ≤40 |
| status | 是 | `present` \| `weak` \| `missing` |
| note | 是 | ≤240 |
| sample_limited | 否 | bool；true ⇒ status 必须 weak |
| evidence | 条件 | `status=present` 时必填；其余鼓励 |

## review_trace（对外）

```text
toc_confidence: 0..1
toc_basis: ≤200
windows_read[]: { id, label, char_count, content_sha256 }
gaps_merged[]: { into_id, from_ids[], reason≤120 }
budget: { max_windows, max_chars, llm_calls }
```

禁止在 API 响应中返回精读原文；日志可截断至 `rubric.review_trace.raw_excerpt_log_max_chars`。

## mode 语义

| mode | 何时 |
|------|------|
| `short_circuit` | Step0：过短或 soft_min 下无强信号 |
| `llm` | 正常判定（含成功的 JSON） |
| `heuristic_fallback` | LLM 不可用，或 JSON 校验失败且修复额度耗尽；`readiness`≤`needs_work`（短输入除外），不产 high gap，summary 含「降级审阅」 |

## 输入（handler params）

| 字段 | 必填 | 说明 |
|------|------|------|
| requirement_text | 是 | 完整正文；调用方禁止截断 |
| title | 否 | 上下文 |
| customer_namespace | 否 | 仅审计；不改 rubric |
| depth | 否 | `standard`（默认）\| `deep` |
| focus_sections | 否 | string[] |
