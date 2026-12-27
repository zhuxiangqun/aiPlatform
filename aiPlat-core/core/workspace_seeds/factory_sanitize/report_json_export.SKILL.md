---
name: report_json_export
description: >-
  汇聚转写/画面/字幕/语音结果，生成结构化报告与统一时间轴并导出 JSON（report_path）。
  全成功 task_status=completed；有 skipped 模态 → completed_with_skips。
  ProgressPoller 可重复调用（缓存命中返回同一报告）。
  禁止把本 Skill 写成「仅进度查询」——进度字段可附带，但主输出必须是报告与时间轴。
execution_type: prompt
version: 1.2.0
status: enabled
completion_criterion: |
  - 输出 report + timeline + report_path
  - 全成功 → task_status/status=completed；有 skipped 模态 → completed_with_skips
  - 缺失模态标注 skipped，不阻塞整单
  - 可被 progress_poller 与 result_dashboard 复用
triggers:
  - 生成报告
  - 导出结果
  - 查看分析结果
  - 任务进度
effects:
  - type: write
    resources: ['filesystem:~/.aiplat/apps/{{app_name}}/reports']
    idempotent: true
    rollback_available: false
input_schema:
  task_id:
    type: string
    required: false
    description: optional; handler creates when absent
  media_ref:
    type: string
    required: false
  video_path:
    type: string
    required: false
  tenant_id:
    type: string
    required: false
  frame_result:
    type: object
    required: false
    description: processor output; flat aliases (keyframes/scene_tags) also accepted
  speech_result:
    type: object
    required: false
    description: processor output; flat aliases (transcript/speech_analysis) also accepted
  subtitle_result:
    type: object
    required: false
    description: processor output; flat aliases (subtitles/skip_reason) also accepted
  skip_reasons:
    type: object
    required: false
    description: per-dimension skip reasons from orchestrator
  segments:
    type: array
    required: false
    description: optional segment bounds for timeline merge
output_schema:
  task_id:
    type: string
    required: true
  status:
    type: string
    required: true
    description: completed|completed_with_skips|failed
  task_status:
    type: string
    required: true
    description: completed when all modalities ok; completed_with_skips when any skipped
  report:
    type: object
    required: true
  timeline:
    type: array
    required: true
  report_path:
    type: string
    required: true
  keyframes:
    type: array
    required: false
  transcript:
    type: string
    required: false
---
# 报告合成与导出

## 输入校验
- task_id / media_ref 至少其一可解析（handler 可自建 task_id）
- 各模态结果与 skip_reasons/segments 可选；全缺时返回空维度 + skip_reason，**不补跑分析**
- *_result 对象优先；常见扁平别名（keyframes/transcript/subtitles）也可写入

## 核心处理
1. 汇聚已有 frame/speech/subtitle（禁止重新执行分析）
2. 生成统一 timeline 与结构化 report；缺失维度写入 skip_reasons
3. 落盘 report_path；全成功 → completed；有 skipped 模态 → completed_with_skips
4. 重复调用可返回缓存（供 progress_poller）

## 错误处理
- 无 task_id → failed
- 部分模态缺失/skipped → 报告内标注，task_status=completed_with_skips
