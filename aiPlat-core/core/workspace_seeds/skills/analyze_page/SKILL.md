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

输入前端注入的「页面地图 / page_data」，输出结构化摘要与建议动作（按钮名必须来自地图）。

## 入口

`core.apps.digital_human.service.analyze_page.analyze_page_map`  
由 `platform_consultant` 按需 `sys_skill_call`。

## 输入

- `page_data`（string，推荐）：本轮画面文本/地图
- `question`（string，可选）：用户问句，用于排序相关按钮

## 反模式

- 编造地图中不存在的按钮
- 代用户点击或填写
