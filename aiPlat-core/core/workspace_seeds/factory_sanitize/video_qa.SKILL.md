---
name: video_qa
description: >-
  基于已生成的结构化视频报告做交互式问答（prompt-only）。
  非 Path0 媒体 handler；禁止命名为 video_downloader 等媒体目录名。
execution_type: prompt
version: 1.0.0
status: enabled
completion_criterion: |
  - 引用报告中的 timeline / transcript / scene_tags 作答
  - 无法从报告推断时明确说明，不编造时间戳
triggers:
  - 视频问答
  - 报告问答
  - ask video
effects: []
input_schema:
  question:
    type: string
    required: true
  report_path:
    type: string
    required: false
  task_id:
    type: string
    required: false
output_schema:
  answer:
    type: string
  citations:
    type: array
---

## 输入校验

1. `question` 非空；否则返回错误「缺少问题」。
2. 若无 `report_path`/`task_id`，尝试从会话上下文取最近报告；仍无则返回「尚无报告可答」。

## 核心处理

1. 读取结构化报告（timeline / transcript / scene_tags / highlights）。
2. 用报告证据回答 `question`；引用含时间区间时写出 `start_ms`/`end_ms`。
3. 证据不足时说明缺口，禁止臆造画面或台词。

## 输出格式

返回 `answer` 与可选 `citations[]`（含 `start_ms`/`end_ms`/`snippet`）。

## 反模式

- 把本 Skill 起名为 `video_downloader` 或其他 Path0 媒体名
- 无报告证据却编造时间轴内容
- 要求用户先传 `task_id` 才能提问（可缺省从上下文解析）
