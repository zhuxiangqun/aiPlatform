---
name: answer_verify
display_name: 答链核对
description: 理解用户所问并核对回复是否答到点（字段题须命中证据字段名）；返回缺口与重试提示。
category: advisory
version: 1.0.0
status: enabled
execution_type: handler
invocation_mode: auto
permissions:
  - llm:generate
effects:
  - type: read
    resources: []
    idempotent: true
    rollback_available: false
---

# answer_verify

## 做什么

对草稿回复做「是否答到所问」核对。字段/表头题若只剩对象清单科普则判失败并给出重试提示。

## 入口

`core.apps.digital_human.service.answer_chain.run_verify_bundle`  
由 `platform_consultant` 在作答后调用；失败则按 `retry_hint` 重答或使用 `fallback`。

## 输入

- `question`（string）：用户原问
- `answer`（string）：待核回复
- `page_data`（string，可选）
- `evidence`（string，可选）：知识 skill 摘录等

## 输出

- `ok` / `gaps` / `ask_type` / `retry_hint` / `fallback` / `field_tokens` / `force_knowledge`

## 反模式

- 把核对失败当成成功直接交付
- 无视 `gaps` 继续空概念科普
