---
name: speech_analyzer
description: >-
  对音轨做 ASR 转写（transcript）与声学粗标签（语种/说话人/情绪/VAD）。
  平台 Path0 handler 执行；task_id / duration_seconds / tenant_id 可选。
  禁止再拆独立 acoustic_tagging Skill。
  无音轨时双写 transcript_status/speech_status=skipped（原因文案可不同）。
execution_type: prompt
version: 1.3.0
status: enabled
completion_criterion: |
  - 输出 transcript（可空）+ transcript_segments
  - 输出 acoustic_labels（language_estimate/speaker_count_estimate/emotion_tendency）
  - 输出 transcript_status / speech_status（completed|skipped|failed）
  - 无音轨时 SKIPPED/空转写；transcript_reason=无可用音轨；speech_reason=该视频无可用音轨
triggers:
  - 语音转写
  - ASR
  - 声学分析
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
    description: optional bound for segment clamps; handler probes when absent
  has_audio:
    type: boolean
    required: false
  tenant_id:
    type: string
    required: false
output_schema:
  task_id:
    type: string
    required: true
  transcript:
    type: string
    required: true
  transcript_segments:
    type: array
    required: false
  vad_segments:
    type: array
    required: false
  acoustic_labels:
    type: object
    required: true
    description: language_estimate/speaker_count_estimate/emotion_tendency
  language_estimate:
    type: string
    required: false
  speaker_count_estimate:
    type: number
    required: false
  emotion_tendency:
    type: string
    required: false
  transcript_status:
    type: string
    required: true
    description: completed|skipped|failed
  transcript_reason:
    type: string
    required: false
  speech_status:
    type: string
    required: true
    description: completed|skipped|failed
  speech_reason:
    type: string
    required: false
  skipped_reason:
    type: string
    required: false
    description: NO_AUDIO_TRACK when no audio track
  skip_reason:
    type: string
    required: false
    description: alias of skipped_reason
  speech_analysis:
    type: object
    required: false
    description: report-side aggregation alias for transcript+acoustic_labels
  status:
    type: string
    required: true
---
# 语音转写与声学分析

## 输入校验
- 需要可解析媒体路径；duration_seconds/task_id/tenant_id 可选
- 分段时间戳若提供：start_sec>=0；若已知 duration 则 end_sec<=duration

## 核心处理
1. ASR → transcript / transcript_segments
2. VAD / 声学粗标签 → acoustic_labels（含 language_estimate 等）；报告侧可用 speech_analysis 聚合别名
3. 无音轨 → 空转写 + transcript_status/speech_status=skipped + skipped_reason=NO_AUDIO_TRACK

## 错误处理
- 无媒体 → failed
- 无音轨 → skipped + NO_AUDIO_TRACK（降级继续）
