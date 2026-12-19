---
name: subtitle_extractor
description: >-
  提取软字幕轨并规范化为 SRT/segments。平台 Path0 handler 执行。
  输入统一用 media_ref / video_path（media_path 为兼容别名）。
  无字幕轨时 skip_reason=NO_SUBTITLE_TRACK（兼写 NO_SOFT_SUBTITLE_TRACK）。
execution_type: prompt
version: 1.3.0
status: enabled
completion_criterion: |
  - 输出 subtitles（含 start_ms/end_ms/text）或空列表
  - 无字幕轨：status=skipped + skip_reason=NO_SUBTITLE_TRACK
triggers:
  - 字幕提取
  - 软字幕
  - SRT
effects:
  - type: write
    resources: [filesystem:~/.aiplat/apps/{{app_name}}/tasks]
    idempotent: true
    rollback_available: false
input_schema:
  media_ref:
    type: string
    required: false
  video_path:
    type: string
    required: false
  media_path:
    type: string
    required: false
    description: alias of media_ref / video_path
  task_id:
    type: string
    required: false
  tenant_id:
    type: string
    required: false
output_schema:
  task_id:
    type: string
    required: true
  status:
    type: string
    required: true
  subtitles:
    type: array
    required: true
  skip_reason:
    type: string
    required: false
    description: NO_SUBTITLE_TRACK when no soft subtitle track
  skipped_reason:
    type: string
    required: false
---
# 字幕提取

## 输入校验
- media_ref / video_path / media_path 任一可解析（handler coerce 统一）
- task_id / tenant_id 可选

## 核心处理
1. 探测软字幕轨；无轨 → skipped + NO_SUBTITLE_TRACK
2. 提取并规范化为 subtitles / srt

## 错误处理
- 无媒体 → failed
- 无字幕轨 → skipped（不阻断整单）
