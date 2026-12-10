---
name: query_platform_knowledge
display_name: 受控平台知识查询
description: 查询业务域 YAML（含必填字段）+ CAPABILITIES/受控 Wiki 短摘；非全库 CRAG；与画面冲突以画面为准。
category: advisory
version: 1.1.0
status: enabled
execution_type: handler
invocation_mode: auto
permissions:
  - llm:generate
effects:
  - type: read
    resources:
      - filesystem:~/.aiplat/ontologies
      - filesystem:~/.aiplat/wiki
    idempotent: true
    rollback_available: false
---

# query_platform_knowledge

## 做什么

按需组装域本体摘要（含各类 `required_fields`）与平台能力摘录，供小朱作答取证。

## 入口

`core.apps.digital_human.service.query_platform_knowledge.query_platform_knowledge`  
由 `platform_consultant` 按需调用。问字段/表头/实体资料时务必调用，并设 `force: true`。

## 输入

- `question`（string）：用户问句
- `page_data`（string，推荐）：含当前域等线索
- `domain_id`（string，可选）
- `force`（bool，可选）：强制产出摘录

## 输出

- `excerpt`：受控短摘（可能含「类必填字段」）
- `domain_id` / `notes`

## 反模式

- 开放 CRAG / 全库乱搜
- 用手册覆盖当前画面实况
