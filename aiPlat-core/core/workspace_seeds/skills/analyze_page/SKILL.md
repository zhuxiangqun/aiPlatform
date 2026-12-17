---
name: analyze_page
display_name: 析页（页面地图）
description: 根据问时页面地图输出本页控件/状态/建议动作；只读，不代点击。
category: advisory
version: 1.1.0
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

# 析页 analyze_page

## 做什么

根据问时 **结构化 DOM**（`page_map` / `context.dom`）输出控件摘要与建议动作；按钮名必须来自地图。

## 入口

`core.apps.digital_human.service.analyze_page.analyze_page_map`  
由 `platform_consultant` 按需 `sys_skill_call`。

## 输入

- `page_map`（object，推荐）：本轮 DOM（`variables.page_map` / `context.dom`）
- `page_data`（string，可选）：pageData 文本实况；旧客户端可含嵌入地图
- `question`（string，可选）：用户问句，用于排序相关按钮

## 反模式

- 编造地图中不存在的按钮
- 代用户点击或填写
- 有 `present|trimmed` 地图仍说「未见页面地图」
