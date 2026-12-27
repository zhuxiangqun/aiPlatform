---
name: frame_analyzer
description: >-
  按间隔抽关键帧并生成画面描述/标签、场景标签、高光与分段边界。平台 Path0 handler 执行真实 ffmpeg。
  task_id / duration_seconds / segments 均可选（handler 可自建 task_id、从媒体探测时长）。
  invent 名 video_vision / vision_* 由工厂 normalize 归一为本 Skill。
  报告侧别名 visual_analysis 映射本 Skill 输出（keyframes/scene_tags 等）。
execution_type: prompt
version: 1.4.0
status: enabled
completion_criterion: |
  - 输出 keyframes（含 timestamp/description）与 keyframe_count
  - 输出 scene_tags / segment_tags / highlights / segment_boundaries（可空列表）
  - 顶层 start / highlight / vision_status（禁止仅嵌套在 vision 对象）
  - 默认 interval_sec=5；场景切换探测失败时回退固定 5s 抽帧
  - 无有效画面标签时降级空列表，不硬失败整单
triggers:
  - 抽帧
  - 画面分析
  - 关键帧
effects:
  - type: write
    resources: ['filesystem:~/.aiplat/apps/{{app_name}}/tasks']
    idempotent: true
    rollback_available: false
input_schema:
  media_ref:
    type: string
    required: false
  video_path:
    type: string
    required: false
  task_id:
    type: string
    required: false
  duration_seconds:
    type: number
    required: false
    description: optional; handler probes media when absent
  interval_sec:
    type: number
    required: false
    description: default 5; scene-detect failure falls back to 5s
  segments:
    type: array
    required: false
    description: optional segment bounds for per-segment sampling
  tenant_id:
    type: string
    required: false
output_schema:
  task_id:
    type: string
    required: true
  keyframes:
    type: array
    required: true
  keyframe_count:
    type: number
    required: true
  captions:
    type: array
    required: false
  scene_tags:
    type: array
    required: true
    description: segments with start/end/labels
  segment_tags:
    type: array
    required: true
    description: alias of scene_tags; items with start/end/tags
  highlights:
    type: array
    required: true
    description: items with start/end/summary
  highlight:
    type: string
    required: true
    description: top-level highlight summary for contains asserts
  start:
    type: number
    required: true
    description: top-level start time (seconds)
  segment_boundaries:
    type: array
    required: true
  visual_analysis:
    type: object
    required: false
    description: report-side alias aggregating keyframes/scene_tags/highlights
  vision_status:
    type: string
    required: false
  vision_reason:
    type: string
    required: false
  status:
    type: string
    required: true
---
# 画面关键帧分析

## 输入校验
- 需要可解析的 media_ref / video_path（或已有 task 落盘视频）
- duration_seconds / task_id / tenant_id / segments 均为可选

## 核心处理
1. 按 interval_sec（默认 5s）或 segments 抽帧；场景切换探测失败 → 回退固定 5s
2. 生成 description/caption 与 scene_tags / segment_tags
3. 输出 keyframes、highlights、segment_boundaries 与顶层 start/highlight
4. 报告侧可用 visual_analysis 作为本输出聚合别名

## 错误处理
- 无媒体 → failed 明确提示
- 空标签分段 → 空列表 + 标注，不中断流水线
