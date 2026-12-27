"""媒体 pack Skill 合同校验（Path0 role → schema/hint 启发式）。

职责：判断 SKILL.md 正文是否满足对应 Path0 role 的 handler 合同。
非目标：不写 FILE 块、不改 harness 编排；合同正文 SSOT 仍在 ``factory_sanitize`` 种子。

入口：``media_pack_contract_ok(role, body)``；单测可直接调 ``*_contract_ok``。
"""

from __future__ import annotations

import re
from typing import Callable, Dict, Optional

_DOWNLOADER_IMPORT_ONLY_HINTS = (
    "创建分析任务",
    "返回 task_id 与 PENDING",
    "status=PENDING",
    "不创建任务",
    "写入审计日志",
)
_DOWNLOADER_MUST_HINTS = ("download", "media_ref", "segments", "duration", "download_status")
_REPORT_PROGRESS_ONLY_HINTS = (
    "进度查询",
    "询问任务进度",
    "current_stage",
    "block_status",
    "处理到哪一步",
)
_REPORT_MUST_HINTS = ("timeline", "report_path", "export_json", "aggregate", "structured report")


def schema_has_any(body: str, keys: tuple) -> bool:
    """正文 output/list schema 是否出现任一字段名。

    Args:
        body: SKILL.md 正文。
        keys: 候选字段名。
    """
    b = body or ""
    for k in keys:
        if re.search(rf"(?m)^(?:\s{{2}}){k}:\s*$", b) or re.search(
            rf"(?m)^\s+-\s*name:\s*{k}\s*$", b
        ):
            return True
        if re.search(rf"(?ms)^output_schema:.*?^\s{{2}}{k}:", b):
            return True
    return False


def schema_input_required(body: str, field: str) -> bool:
    """input_schema 是否将 ``field`` 标为 required: true。

    Args:
        body: SKILL.md 正文。
        field: 字段名。
    """
    b = body or ""
    m = re.search(r"(?ms)^input_schema:\n(.*?)(?=^[a-z_]+:|\Z)", b)
    block = m.group(1) if m else b
    fm = re.search(
        rf"(?ms)^\s{{2}}{re.escape(field)}:\n(.*?)(?=^\s{{2}}[a-z_]+:|\Z)",
        block,
    )
    if not fm:
        return False
    return bool(re.search(r"(?m)^\s{4}required:\s*true\s*$", fm.group(1)))


def schema_output_required(body: str, field: str) -> bool:
    """output_schema 是否将 ``field`` 标为 required: true（不含同级字段）。

    Args:
        body: SKILL.md 正文。
        field: 字段名。
    """
    b = body or ""
    m = re.search(r"(?ms)^output_schema:\n(.*?)(?=^[a-z_]+:|\Z)", b)
    block = m.group(1) if m else b
    fm = re.search(
        rf"(?ms)^\s{{2}}{re.escape(field)}:\n(.*?)(?=^\s{{2}}[a-z_]+:|\Z)",
        block,
    )
    if not fm:
        return False
    return bool(re.search(r"(?m)^\s{4}required:\s*true\s*$", fm.group(1)))


def downloader_contract_ok(body: str) -> bool:
    """ingress / video_downloader 合同是否满足。

    Args:
        body: SKILL.md 正文。
    """
    has_media = schema_has_any(body, ("media_ref", "video_path", "file_path"))
    has_dur = schema_has_any(body, ("duration_seconds", "duration_sec", "duration"))
    has_seg = schema_has_any(body, ("segments",))
    has_status = schema_has_any(body, ("download_status", "status"))
    # skill_routing / orchestrator SOP 依赖音轨与软字幕探测布尔
    has_probe = schema_has_any(body, ("has_audio",)) and schema_has_any(
        body, ("has_soft_subtitle", "has_subtitle", "has_subtitle_track")
    )
    text = body or ""
    import_only = sum(1 for h in _DOWNLOADER_IMPORT_ONLY_HINTS if h in text) >= 2
    must = sum(1 for h in _DOWNLOADER_MUST_HINTS if h.lower() in text.lower() or h in text)
    if import_only and must < 2:
        return False
    # Path0 handler auto-creates task_id — must not require it for ingress UI
    if schema_input_required(body, "task_id"):
        return False
    return bool(has_media and has_dur and has_seg and has_status and has_probe)


def report_contract_ok(body: str) -> bool:
    """aggregator / 报告导出合同是否满足。

    Args:
        body: SKILL.md 正文。
    """
    has_report = schema_has_any(body, ("report", "report_json"))
    has_tl = schema_has_any(body, ("timeline",))
    has_path = schema_has_any(body, ("report_path",))
    text = body or ""
    progress_only = sum(1 for h in _REPORT_PROGRESS_ONLY_HINTS if h in text) >= 2
    must = sum(1 for h in _REPORT_MUST_HINTS if h.lower() in text.lower() or h in text)
    if progress_only and must < 2:
        return False
    if schema_input_required(body, "tenant_id"):
        return False
    # FR-008 / TQ-019：timeline 须声明且 required（空列表也算存在）。
    # 为什么：勿用「timeline 后任意 required:true」——会误吃同级 report_path 的 required。
    tl_required = schema_output_required(body, "timeline")
    has_skip_status = "completed_with_skips" in text
    return bool(has_report and has_tl and has_path and tl_required and has_skip_status)


def frame_contract_ok(body: str) -> bool:
    """vision / frame_analyzer 合同是否满足。

    Args:
        body: SKILL.md 正文。
    """
    if schema_input_required(body, "task_id"):
        return False
    if schema_input_required(body, "duration_seconds"):
        return False
    if schema_input_required(body, "tenant_id"):
        return False
    has_frames = schema_has_any(
        body, ("keyframes", "keyframe_count", "captions", "descriptions")
    )
    has_scene = schema_has_any(body, ("scene_tags", "vision_tags", "labels"))
    has_hl = schema_has_any(body, ("highlights", "highlight"))
    has_bounds = schema_has_any(body, ("segment_boundaries", "segments"))
    has_seg_tags = schema_has_any(body, ("segment_tags",))
    has_start = schema_has_any(body, ("start",))
    # PRD/AD：默认抽帧间隔 5s；正文仍写「默认 10s」→ 整文件换 canonical
    text_l = (body or "").lower()
    if (
        "默认 10s" in (body or "")
        or "默认10s" in (body or "")
        or "默认 10" in (body or "")
        or "默认10" in (body or "")
        or "default 10s" in text_l
        or "default 10" in text_l
        or "interval_sec（默认 10" in (body or "")
        or "interval_sec(默认 10" in (body or "")
    ):
        return False
    return bool(
        has_frames and has_scene and has_hl and has_bounds and has_seg_tags and has_start
    )


def speech_contract_ok(body: str) -> bool:
    """speech / speech_analyzer 合同是否满足。

    Args:
        body: SKILL.md 正文。
    """
    if schema_input_required(body, "task_id"):
        return False
    if schema_input_required(body, "duration_seconds"):
        return False
    if schema_input_required(body, "tenant_id"):
        return False
    has_asr = schema_has_any(body, ("transcript", "transcript_text", "transcript_segments"))
    has_acoustic = schema_has_any(
        body,
        (
            "acoustic_labels",
            "acoustic_tags",
            "language_estimate",
            "speaker_count_estimate",
            "emotion_tendency",
        ),
    )
    has_dual = schema_has_any(body, ("transcript_status",)) and schema_has_any(
        body, ("speech_status",)
    )
    has_skip = schema_has_any(body, ("skipped_reason", "skip_reason", "NO_AUDIO_TRACK"))
    return bool(has_asr and has_acoustic and has_dual and has_skip)


def subtitle_contract_ok(body: str) -> bool:
    """subtitle / subtitle_extractor 合同是否满足。

    Args:
        body: SKILL.md 正文。
    """
    if schema_input_required(body, "task_id"):
        return False
    if schema_input_required(body, "tenant_id"):
        return False
    has_ref = schema_has_any(body, ("media_ref", "video_path"))
    has_subs = schema_has_any(body, ("subtitles", "subtitle", "srt"))
    has_skip = schema_has_any(
        body, ("skip_reason", "skipped_reason", "NO_SOFT_SUBTITLE_TRACK", "NO_SUBTITLE_TRACK")
    )
    text = body or ""
    has_primary = "NO_SOFT_SUBTITLE_TRACK" in text
    return bool(has_ref and has_subs and has_skip and has_primary)


_ROLE_CONTRACT_OK: Dict[str, Callable[[str], bool]] = {
    "ingress": downloader_contract_ok,
    "aggregator": report_contract_ok,
    "vision": frame_contract_ok,
    "speech": speech_contract_ok,
    "subtitle": subtitle_contract_ok,
}


def media_pack_contract_ok(role: str, body: str) -> Optional[bool]:
    """按 Path0 role 校验 SKILL.md 合同；未知 role 返回 None。

    Args:
        role: Path0 角色名（ingress/vision/speech/subtitle/aggregator）。
        body: SKILL.md 正文。

    Returns:
        True/False；role 无校验器时 None（调用方应跳过）。
    """
    fn = _ROLE_CONTRACT_OK.get(str(role or "").strip())
    if fn is None:
        return None
    return bool(fn(body or ""))


def media_pack_contract_roles() -> tuple:
    """已注册合同校验的 Path0 role 名元组。"""
    return tuple(_ROLE_CONTRACT_OK.keys())
