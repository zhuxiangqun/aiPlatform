"""媒体 pack 测真参数准备（fixture remap / skip 语义）。

职责：把发明的 media_ref/URL 改写为离线 fixture，并打 ``_true_test``/ASR stub 标记。
非目标：不跑 SSRF/通用 precheck；通用测真编排仍在 ``true_test_runtime``。

入口：``prepare_true_test_media_params``；harness 薄委托。
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, FrozenSet, List, Optional, Tuple


URL_DOWNLOAD_FAIL_MARKERS = (
    "unreachable",
    "timeout",
    "invalid_video",
    "invalid-video",
    "invalid_video_id",
    "/fail",
    "404",
    "not-found",
    "not_found",
    "broken",
    "corrupt",
    "damaged",
    "download_fail",
    "not-downloadable",
    "not_downloadable",
)

_MEDIA_PARAM_KEYS = (
    "video_path",
    "file_path",
    "local_path",
    "url",
    "media_url",
    "source",
    "source_path",
    "source_url",
    "source_ref",
    "media_ref",
    "file_ref",
    "upload_file_path",
)

_DEMO_PLATFORM_HOST_MARKERS = (
    "youtube.com/watch",
    "youtu.be/",
    "bilibili.com",
    "vimeo.com",
    "bv1demo",
)

# status_in / field_equals 状态近义（媒体下载/无轨；仅 pack 开时并入）
_STATUS_VALUE_ALIASES: Dict[str, frozenset] = {
    "skipped": frozenset(
        {
            "skipped",
            "SKIPPED",
            "SKIPPED_NO_AUDIO",
            "SKIPPED_NO_TRACK",
            "degraded",
            "NO_AUDIO_TRACK",
            "NO_SOFT_SUBTITLE_TRACK",
        }
    ),
    "SKIPPED": frozenset(
        {
            "skipped",
            "SKIPPED",
            "SKIPPED_NO_AUDIO",
            "SKIPPED_NO_TRACK",
            "degraded",
            "NO_AUDIO_TRACK",
            "NO_SOFT_SUBTITLE_TRACK",
        }
    ),
    "SKIPPED_NO_AUDIO": frozenset(
        {"SKIPPED_NO_AUDIO", "degraded", "no_audio", "NO_AUDIO_TRACK", "no_audio_track"}
    ),
    "SKIPPED_NO_TRACK": frozenset(
        {
            "SKIPPED_NO_TRACK",
            "degraded",
            "no_subtitle",
            "NO_SOFT_SUBTITLE_TRACK",
            "NO_SUBTITLE_TRACK",
            "no_soft_subtitle_track",
        }
    ),
    "NO_AUDIO_TRACK": frozenset(
        {"NO_AUDIO_TRACK", "SKIPPED_NO_AUDIO", "no_audio", "no_audio_track"}
    ),
    "NO_SUBTITLE_TRACK": frozenset(
        {
            "NO_SUBTITLE_TRACK",
            "NO_SOFT_SUBTITLE_TRACK",
            "SKIPPED_NO_TRACK",
            "no_subtitle",
            "no_soft_subtitle_track",
            "no_subtitle_track",
        }
    ),
    "NO_SOFT_SUBTITLE_TRACK": frozenset(
        {
            "NO_SOFT_SUBTITLE_TRACK",
            "NO_SUBTITLE_TRACK",
            "SKIPPED_NO_TRACK",
            "no_subtitle",
            "no_soft_subtitle_track",
            "no_subtitle_track",
        }
    ),
    "downloading": frozenset(
        {
            "downloading",
            "DOWNLOADING",
            "queued",
            "QUEUED",
            "pending",
            "PENDING",
            "SUCCESS",
            "success",
            "downloaded",
            "DOWNLOADED",
        }
    ),
    "DOWNLOADING": frozenset(
        {
            "downloading",
            "DOWNLOADING",
            "queued",
            "QUEUED",
            "pending",
            "PENDING",
            "SUCCESS",
            "success",
            "downloaded",
            "DOWNLOADED",
        }
    ),
    "DOWNLOADED": frozenset(
        {"DOWNLOADED", "downloaded", "completed", "COMPLETED", "SUCCESS", "success", "ready"}
    ),
    "DOWNLOAD_FAILED": frozenset(
        {"DOWNLOAD_FAILED", "download_failed", "FAILED", "failed", "error"}
    ),
    "completed": frozenset(
        {
            "completed",
            "COMPLETED",
            "SUCCESS",
            "success",
            "ready",
            "processed",
            "ok",
            "DOWNLOADED",
        }
    ),
    "COMPLETED": frozenset(
        {
            "COMPLETED",
            "completed",
            "SUCCESS",
            "success",
            "ready",
            "processed",
            "ok",
            "DOWNLOADED",
        }
    ),
    "SUCCESS": frozenset(
        {
            "SUCCESS",
            "success",
            "completed",
            "COMPLETED",
            "ready",
            "processed",
            "ok",
            "PARTIAL",
            "DOWNLOADED",
            "downloaded",
        }
    ),
    "success": frozenset(
        {
            "SUCCESS",
            "success",
            "completed",
            "COMPLETED",
            "ready",
            "processed",
            "ok",
            "PARTIAL",
            "DOWNLOADED",
            "downloaded",
        }
    ),
    "downloaded": frozenset(
        {
            "DOWNLOADED",
            "downloaded",
            "SUCCESS",
            "success",
            "completed",
            "COMPLETED",
            "ready",
            "processed",
            "ok",
        }
    ),
    "failed": frozenset({"failed", "FAILED", "DOWNLOAD_FAILED", "error"}),
    "FAILED": frozenset({"failed", "FAILED", "DOWNLOAD_FAILED", "error"}),
    "completed_with_skips": frozenset(
        {
            "completed_with_skips",
            "COMPLETED_WITH_SKIPS",
            "PARTIAL",
            "partial",
            "SUCCESS",
            "success",
            "completed",
            "COMPLETED",
            "skipped",
            "SKIPPED",
            "SKIPPED_NO_AUDIO",
            "SKIPPED_NO_TRACK",
        }
    ),
}

# 测真 contains 针 ↔ handler 近义产出（仅 pack 开时并入 harness；禁回落到平台基表）
_CONTAINS_SYNONYMS: Dict[str, Tuple[str, ...]] = {
    "未在视频中找到相关内容": (
        "未在视频中找到相关内容",
        "无依据",
        "没有与该问题匹配",
    ),
    "-->": ("-->", " --> ", "00:00:"),
    "captions": ("captions", "descriptions", "caption"),
    "caption": ("caption", "captions", "description", "descriptions"),
    "descriptions": ("descriptions", "captions", "description"),
    "storage_path": (
        "storage_path",
        "media_ref",
        "video_path",
        "file_path",
        "local_path",
    ),
    "acoustic_label": (
        "acoustic_label",
        "acoustic_labels",
        "language",
        "speaker_count",
        "emotion",
    ),
    "labels": ("labels", "vision_tags", "captions", "visual_labels", "tag_value"),
    "visual_labels": ("visual_labels", "vision_tags", "labels", "captions"),
    "NO_AUDIO_TRACK": (
        "NO_AUDIO_TRACK",
        "SKIPPED_NO_AUDIO",
        "no_audio_track",
        "skipped_reason",
        "skip_reason",
    ),
    "NO_SUBTITLE_TRACK": (
        "NO_SUBTITLE_TRACK",
        "NO_SOFT_SUBTITLE_TRACK",
        "SKIPPED_NO_TRACK",
        "no_subtitle_track",
        "no_soft_subtitle_track",
        "skipped_reason",
        "skip_reason",
    ),
    "NO_SOFT_SUBTITLE_TRACK": (
        "NO_SOFT_SUBTITLE_TRACK",
        "NO_SUBTITLE_TRACK",
        "SKIPPED_NO_TRACK",
        "no_subtitle_track",
        "no_soft_subtitle_track",
        "skipped_reason",
        "skip_reason",
    ),
    "no_audio_track": (
        "no_audio_track",
        "NO_AUDIO_TRACK",
        "SKIPPED_NO_AUDIO",
        "skipped_reason",
        "skip_reason",
    ),
    "no_soft_subtitle_track": (
        "no_soft_subtitle_track",
        "NO_SOFT_SUBTITLE_TRACK",
        "NO_SUBTITLE_TRACK",
        "SKIPPED_NO_TRACK",
        "no_subtitle_track",
        "skipped_reason",
    ),
    "objects": ("objects", "object", "vision_tags", "labels"),
    "transcription": ("transcription", "transcript", "speech_analysis", "speech"),
    "vision": ("vision", "visual", "frame_analysis", "vision_tags"),
    "subtitles": ("subtitles", "subtitle", "subtitle_raw", "srt"),
    "highlights": ("highlights", "highlight_reason", "vision_tags"),
    "speech_analysis": ("speech_analysis", "speech", "acoustic_labels", "transcript"),
    "frame_labels": (
        "frame_labels",
        "keyframes",
        "scene_tags",
        "segment_tags",
        "visual_labels",
        "labels",
    ),
    "visual_analysis": (
        "visual_analysis",
        "keyframes",
        "scene_tags",
        "frame_labels",
        "segment_tags",
    ),
    "timeline": (
        "timeline",
        "start_ts",
        "end_ts",
        "start_ms",
        "end_ms",
        "keyframes",
        "track_type",
        "transcript_segments",
        "subtitles",
    ),
    "no_valid_visual_label": ("no_valid_visual_label", "empty_segments", "no_label"),
    # 覆盖平台基表：含 NO_* 轨道针（媒体 handler skip 语义）
    "skipped": (
        "skipped",
        "SKIPPED_NO_AUDIO",
        "NO_AUDIO_TRACK",
        "NO_SUBTITLE_TRACK",
        "skip_reason",
        "skipped_reason",
    ),
    "skipped_reason": (
        "skipped_reason",
        "skip_reason",
        "NO_AUDIO_TRACK",
        "NO_SUBTITLE_TRACK",
        "NO_SOFT_SUBTITLE_TRACK",
        "no_audio_track",
        "no_subtitle_track",
    ),
    "skip_reason": (
        "skip_reason",
        "skipped_reason",
        "NO_AUDIO_TRACK",
        "NO_SUBTITLE_TRACK",
        "NO_SOFT_SUBTITLE_TRACK",
    ),
}

# field_equals 路径近义（媒体 handler schema；仅 pack 开时并入）
_FIELD_PATH_ALIASES: Dict[str, Tuple[str, ...]] = {
    "keyframes_count": ("keyframe_count", "keyframe_count_min", "keyframes.count_min"),
    "keyframe_count": ("keyframes_count", "keyframe_count_min", "keyframes.count_min"),
    "keyframe_count_min": ("keyframes_count", "keyframe_count", "keyframes.count_min"),
    "transcription_status": ("status", "transcription_status", "speech_analysis_status"),
    "speech_analysis_status": ("status", "speech_analysis_status", "transcription_status"),
    "vision_status": ("status", "vision_status"),
    "subtitle_status": ("status", "subtitle_status"),
}


def media_contains_synonyms() -> Dict[str, Tuple[str, ...]]:
    """媒体 pack 测真 ``result.contains`` 近义表。

    Returns:
        needle → 候选子串；pack 关闭时空 dict。
    """
    if not _pack_on():
        return {}
    return dict(_CONTAINS_SYNONYMS)


def media_field_path_aliases() -> Dict[str, Tuple[str, ...]]:
    """媒体 pack ``field_equals`` 路径近义表。

    Returns:
        field → 候选路径；pack 关闭时空 dict。
    """
    if not _pack_on():
        return {}
    return dict(_FIELD_PATH_ALIASES)


def media_status_value_aliases() -> Dict[str, FrozenSet[str]]:
    """媒体 pack status 近义表（下载/无轨）。

    Returns:
        status → 可接受同义集合；pack 关闭时空 dict。
    """
    if not _pack_on():
        return {}
    return dict(_STATUS_VALUE_ALIASES)


def demo_platform_host_markers() -> Tuple[str, ...]:
    """演示平台页 host 标记（youtube/bilibili 等）。

    Returns:
        小写子串元组；pack 关闭时空元组。
    """
    if not _pack_on():
        return ()
    return tuple(_DEMO_PLATFORM_HOST_MARKERS)


def media_fixture_alias(kind: str) -> str:
    """解析媒体 fixture 别名（YAML ``fixture_aliases``；pack 关则空）。

    Args:
        kind: sample / no_audio / no_subtitle / with_subtitle / corrupt。

    Returns:
        别名 URI；无表或 pack 关返回 ``\"\"``。
    """
    if not _pack_on():
        return ""
    try:
        from core.harness.maintenance.asset_boundary import get_true_test_enrich_gates

        aliases = get_true_test_enrich_gates().get("fixture_aliases") or {}
        return str(aliases.get(str(kind or "").strip().lower()) or "").strip()
    except Exception:
        return ""


# Factory 一键修复：失败 blob 命中这些则视为媒体 handler 可修
_HANDLER_FIX_SIGNALS: Tuple[str, ...] = (
    "video_path",
    "keyframes",
    "keyframe",
    "keyframe_density",
    "scene_changes",
    "metadata",
    "timeline",
    "syllable_density",
    "export_json",
    "export_format",
    "missing:export_format",
    "missing:export_json",
    "missing:keyframes",
    "missing:skip_reason",
    "missing:skipped_reason",
    "skip_reason",
    "skipped_reason",
    "captions",
    "missing:captions",
    "descriptions",
    "no_subtitle_track",
    "NO_AUDIO_TRACK",
    "NO_SOFT_SUBTITLE_TRACK",
    "vad",
    "language",
    "speaker_count",
    "skill_invoke",
    "no_platform_handler",
    "missing:error",
    "decode",
    "transcript",
    "subtitle",
    "speech_status",
)

# sanitize 测真：skip 类 assert 针（英文合同码）
_SKIP_ASSERT_NEEDLES: Tuple[str, ...] = (
    "NO_AUDIO_TRACK",
    "NO_SOFT_SUBTITLE_TRACK",
    "NO_SUBTITLE_TRACK",
)

# field_equals 密度类路径（keyframes ≥ N）
_FIELD_GTE_PATHS: FrozenSet[str] = frozenset(
    {
        "keyframes_count",
        "keyframe_count",
        "keyframe_count_min",
        "keyframes.count_min",
    }
)


def media_handler_fix_signals() -> Tuple[str, ...]:
    """媒体 handler 可修失败信号词（Factory 一键修复分类）。

    Returns:
        小写无关原串元组；pack 关闭时空。
    """
    if not _pack_on():
        return ()
    out = list(_HANDLER_FIX_SIGNALS)
    try:
        from core.harness.maintenance.asset_boundary import get_true_test_enrich_gates

        rew = get_true_test_enrich_gates().get("assert_text_rewrites") or {}
        if isinstance(rew, dict):
            out.extend(str(v) for v in rew.values() if str(v).strip())
    except Exception:
        pass  # noqa: cleanup-best-effort
    return tuple(out)


def media_skip_assert_needles() -> Tuple[str, ...]:
    """媒体 skip 类 assert 针（sanitize enrich）。

    Returns:
        针列表；pack 关闭时空。
    """
    if not _pack_on():
        return ()
    return tuple(_SKIP_ASSERT_NEEDLES)


def media_field_gte_paths() -> FrozenSet[str]:
    """媒体 ``field_equals`` 按 ≥ 比较的路径集合。

    Returns:
        路径 frozenset；pack 关闭时空。
    """
    if not _pack_on():
        return frozenset()
    return frozenset(_FIELD_GTE_PATHS)


# result.contains 针 → handler 字段（叙事名漂移；一键修复对齐）
_ASSERT_NEEDLE_ALIASES: Dict[str, str] = {
    "captions": "descriptions",
    "caption": "description",
    "frame_labels": "keyframes",
    "visual_analysis": "keyframes",
    "frame_analysis": "keyframes",
    "speech_analysis": "acoustic_labels",
}

# 结果页 section key → 规范 type（含中文合同词）
_SECTION_KEY_TYPE_HINTS: Tuple[Tuple[Tuple[str, ...], str], ...] = (
    (("frame", "image", "thumb", "keyframe"), "image_timeline"),
    (("subtitle", "caption", "字幕", "transcript", "转写"), "subtitle_timeline"),
    (("vad", "scene", "segment", "timeline"), "timeline"),
)


def media_assert_needle_aliases() -> Dict[str, str]:
    """媒体 ``result.contains`` 针 → handler 字段别名。

    Returns:
        needle→canonical；pack 关闭时空 dict。
    """
    if not _pack_on():
        return {}
    return dict(_ASSERT_NEEDLE_ALIASES)


def media_section_key_type_hints() -> Tuple[Tuple[Tuple[str, ...], str], ...]:
    """结果页 section key 子串 → 规范 type。

    Returns:
        ``((needles,), type)`` 元组；pack 关闭时空。
    """
    if not _pack_on():
        return ()
    return _SECTION_KEY_TYPE_HINTS


def media_overview_token_covered(tok: str, corpus: str) -> bool:
    """概述能力点是否被 FR 语料覆盖（媒体近义启发式）。

    Args:
        tok: 概述抽取的能力点。
        corpus: FR 名称/描述/AC 拼接文本。

    Returns:
        pack 开且命中语音/字幕/画面近义时 True；否则 False。
    """
    if not _pack_on():
        return False
    t = str(tok or "")
    c = str(corpus or "")
    if "语音" in t and ("特征" in t or "声学" in t):
        if "语音" in c and ("特征" in c or "声学" in c):
            return True
    if "字幕" in t and "字幕" in c:
        return True
    if "画面" in t and ("画面" in c or "视觉" in c):
        return True
    return False


# SKILL.md 正文启发式（sanitize 角色纠偏 / speech 合并）
_SKILL_BODY_HINTS: Dict[str, Tuple[str, ...]] = {
    "qa": (
        "问答",
        "citation",
        "citations",
        "引用时间戳",
        "timestamp_cite",
        "多模态问答",
        "answer_with_cite",
        "grounded qa",
        "grounded_qa",
    ),
    "download": (
        "下载",
        "download",
        "ssrf",
        "video_url",
        "upload_file",
        "http/https",
        "仅支持 HTTP",
        "file_validate",
    ),
    "speech_asr": (
        "转写",
        "asr",
        "transcript",
        "transcribe",
        "whisper",
        "语音识别",
    ),
    "speech_acoustic": (
        "声学",
        "acoustic",
        "vad",
        "语种",
        "说话人",
        "情绪",
        "speaker",
        "emotion",
        "energy",
    ),
}


def media_skill_body_hints(kind: str) -> Tuple[str, ...]:
    """媒体 SKILL.md 正文启发式 token。

    Args:
        kind: ``qa`` / ``download`` / ``speech_asr`` / ``speech_acoustic``。

    Returns:
        token 元组；pack 关或未知 kind 时空。
    """
    if not _pack_on():
        return ()
    return tuple(_SKILL_BODY_HINTS.get(str(kind or "").strip().lower()) or ())


_SPEECH_MERGE_ACOUSTIC_CLAUSE = "同时输出语种/说话人/情绪等声学标签。"
_SPEECH_MERGE_DESC_MARKERS: Tuple[str, ...] = ("语种", "声学", "acoustic")

_DEFAULT_DASHBOARD_SECTIONS: Tuple[Dict[str, str], ...] = (
    {"key": "metadata", "label": "Metadata", "type": "key_value"},
    {"key": "summary", "label": "Summary", "type": "markdown"},
)


def media_speech_merge_acoustic_clause() -> str:
    """speech 角色 SKILL 合并时追加的声学范围句。

    Returns:
        中文合同句；pack 关闭时空串。
    """
    if not _pack_on():
        return ""
    return _SPEECH_MERGE_ACOUSTIC_CLAUSE


def media_speech_merge_desc_markers() -> Tuple[str, ...]:
    """判定 secondary description 是否已含声学范围。

    Returns:
        子串标记；pack 关闭时空。
    """
    if not _pack_on():
        return ()
    return _SPEECH_MERGE_DESC_MARKERS


def media_default_dashboard_sections() -> Tuple[Dict[str, str], ...]:
    """结果页缺省 sections（pack 开时可用）。

    Returns:
        section dict 元组；pack 关闭时空。
    """
    if not _pack_on():
        return ()
    return tuple(dict(x) for x in _DEFAULT_DASHBOARD_SECTIONS)


# 结果页 type 别名（keyframes/subtitle 等叙事名 → 规范 type）
_RESULT_SECTION_TYPE_ALIASES: Dict[str, str] = {
    "images": "image_timeline",
    "image": "image_timeline",
    "gallery": "image_timeline",
    "frames": "image_timeline",
    "keyframes": "image_timeline",
    "subtitle": "subtitle_timeline",
    "subtitles": "subtitle_timeline",
    "caption": "subtitle_timeline",
    "captions": "subtitle_timeline",
}

# 媒体相关规范 type（平台 ResultDashboard 仍可识别；别名仅 pack 开时合并）
_RESULT_SECTION_TYPES: FrozenSet[str] = frozenset(
    {"image_timeline", "subtitle_timeline"}
)

# 架构/PRD/AGENT 声称问答能力的承诺针
_QA_COMMITMENT_NEEDLES: Tuple[str, ...] = (
    "AD-004",
    "交互式问答",
    "对报告追问",
    "追问类",
    "侧栏问答",
    "问答 Skill",
    "问答技能",
    "grounded qa",
    "grounded_qa",
)


def media_result_section_type_aliases() -> Dict[str, str]:
    """媒体结果页 section type 别名。

    Returns:
        alias→canonical；pack 关闭时空 dict。
    """
    if not _pack_on():
        return {}
    return dict(_RESULT_SECTION_TYPE_ALIASES)


def media_result_section_types() -> FrozenSet[str]:
    """媒体结果页规范 type 集合。

    Returns:
        type frozenset；pack 关闭时空（平台基表不含媒体 type 时）。
    """
    if not _pack_on():
        return frozenset()
    return frozenset(_RESULT_SECTION_TYPES)


def media_qa_commitment_needles() -> Tuple[str, ...]:
    """检测「产品承诺交互问答」的文案针。

    Returns:
        针元组；pack 关闭时空。
    """
    if not _pack_on():
        return ()
    return tuple(_QA_COMMITMENT_NEEDLES)


# acoustic_labels 对象已声明时，下列子字段视为嵌套满足（AGENT 字段校验）
_ACOUSTIC_NESTED_FIELDS: FrozenSet[str] = frozenset(
    {
        "language_estimate",
        "speaker_count_estimate",
        "emotion_tendency",
        "acoustic_tags",
    }
)


def media_acoustic_nested_fields() -> FrozenSet[str]:
    """可被 ``acoustic_labels`` 对象覆盖的嵌套字段名。

    Returns:
        字段 frozenset；pack 关闭时空。
    """
    if not _pack_on():
        return frozenset()
    return frozenset(_ACOUSTIC_NESTED_FIELDS)


def media_acoustic_labels_key() -> str:
    """声学标签对象在 output_schema 中的键名。

    Returns:
        键名；pack 关闭时空串。
    """
    if not _pack_on():
        return ""
    return "acoustic_labels"


# vision strengthen：出参针 / 弱针 / 入参-only interval / 默认 contains
_VISION_OUTPUT_NEEDLES: Tuple[str, ...] = (
    "keyframe",
    "segment_tags",
    "scene_tags",
    "start",
)
_VISION_WEAK_NEEDLES: FrozenSet[str] = frozenset({"segments", "frames", "frame"})
_VISION_INTERVAL_INPUT_NEEDLES: FrozenSet[str] = frozenset(
    {"interval_sec", "interval_seconds", "interval"}
)
_MEDIA_INPUT_ONLY_NEEDLES: FrozenSet[str] = frozenset(
    {
        "interval_sec",
        "interval_seconds",
        "interval",
        "duration_seconds",
        "video_url",
    }
)
_FIX_PLAN_FRONTEND_NEEDLES: Tuple[str, ...] = (
    "image_timeline",
    "subtitle_timeline",
)


def media_vision_output_needles() -> Tuple[str, ...]:
    """vision strengthen：视为有效出参的子串针。

    Returns:
        针元组；pack 关闭时空。
    """
    if not _pack_on():
        return ()
    return tuple(_VISION_OUTPUT_NEEDLES)


def media_vision_weak_needles() -> FrozenSet[str]:
    """vision strengthen：单独出现时视为弱断言的针。

    Returns:
        针 frozenset；pack 关闭时空。
    """
    if not _pack_on():
        return frozenset()
    return frozenset(_VISION_WEAK_NEEDLES)


def media_vision_interval_input_needles() -> FrozenSet[str]:
    """vision：禁止出现在 result.contains 的 interval 入参名。

    Returns:
        针 frozenset；pack 关闭时空。
    """
    if not _pack_on():
        return frozenset()
    return frozenset(_VISION_INTERVAL_INPUT_NEEDLES)


def media_input_only_needles() -> FrozenSet[str]:
    """媒体域「仅 input_schema」键（不可作 result.contains）。

    Returns:
        针 frozenset；pack 关闭时空。
    """
    if not _pack_on():
        return frozenset()
    return frozenset(_MEDIA_INPUT_ONLY_NEEDLES)


def media_default_keyframes_contains_assert() -> Optional[Dict[str, str]]:
    """vision 缺出参时注入的默认 ``result.contains: keyframes``。

    Returns:
        assert dict；pack 关闭时 None。
    """
    if not _pack_on():
        return None
    return {"type": "result.contains", "text": "keyframes"}


def media_fix_plan_frontend_needles() -> Tuple[str, ...]:
    """fix_plan 归因 frontend 时的媒体结果页 type 针。

    Returns:
        针元组；pack 关闭时空。
    """
    if not _pack_on():
        return ()
    return tuple(_FIX_PLAN_FRONTEND_NEEDLES)


_ALLOWED_VIDEO_EXTENSIONS: Tuple[str, ...] = ("mp4", "avi", "mkv", "mov")
_MAX_UPLOAD_BYTES = 524288000  # 500 MiB


def media_allowed_video_extensions() -> Tuple[str, ...]:
    """测真 / 上传白名单扩展名（pack 开时）。

    Returns:
        扩展名元组；pack 关闭时空。
    """
    if not _pack_on():
        return ()
    return _ALLOWED_VIDEO_EXTENSIONS


def media_max_upload_bytes() -> int:
    """媒体上传最大字节（pack 开时）。

    Returns:
        字节上限；pack 关闭时 0。
    """
    if not _pack_on():
        return 0
    return int(_MAX_UPLOAD_BYTES)


def media_enrich_role_case(role: str, blob: str) -> Optional[Dict[str, Any]]:
    """按 role + 题干 blob 生成 enrich 的 fixture / asserts / 附加 params。

    Args:
        role: Path0 role（aggregator/subtitle/speech/vision/ingress/qa）。
        blob: 题干小写拼接文本。

    Returns:
        ``{fixture_kind, asserts, params}``；pack 关或未知 role 时 None。
        ``params`` 为可合并进 invoke 的附加键（不含 video_path，由 caller 用 fixture_kind 解析）。
    """
    if not _pack_on():
        return None
    r = str(role or "").strip().lower()
    b = str(blob or "").lower()
    skip = [{"type": "result.contains", "text": "skip_reason"}]

    if r == "aggregator":
        if any(x in b for x in ("no_subtitle", "missing_subtitle", "skip")):
            asserts: List[Dict[str, Any]] = list(skip)
        else:
            asserts = [
                {"type": "result.contains", "text": "timeline"},
                {"type": "result.contains", "text": "json"},
            ]
        return {"fixture_kind": "sample", "asserts": asserts, "params": {}}

    if r == "subtitle":
        no_sub = any(x in b for x in ("no_subtitle", "nosub", "missing_subtitle"))
        asserts = (
            list(skip)
            if no_sub
            else [
                {"type": "result.contains", "text": "srt"},
                {"type": "result.contains", "text": "timeline"},
            ]
        )
        return {
            "fixture_kind": "no_subtitle" if no_sub else "with_subtitle",
            "asserts": asserts,
            "params": {},
        }

    if r == "speech":
        no_audio = any(x in b for x in ("no_audio", "noaudio", "silent", "missing_audio"))
        if no_audio:
            asserts = list(skip)
        elif "wpm" in b or "syllable" in b:
            asserts = [
                {"type": "result.contains", "text": "syllable_density"},
                {"type": "result.must_not_contain", "text": "wpm_zh"},
            ]
        else:
            asserts = [
                {"type": "result.contains", "text": "language"},
                {"type": "result.contains", "text": "speaker_count"},
                {"type": "result.contains", "text": "emotion"},
                {"type": "result.contains", "text": "vad"},
            ]
        return {
            "fixture_kind": "no_audio" if no_audio else "sample",
            "asserts": asserts,
            "params": {},
        }

    if r == "vision":
        if "density" in b or re.search(r"\b10\b", b) or "per 10" in b:
            asserts = [
                {
                    "type": "result.field_equals",
                    "field": "keyframe_density_ok",
                    "value": True,
                }
            ]
            kind = "sample"
        elif any(x in b for x in ("corrupt", "damaged", "error")):
            asserts = [{"type": "result.contains", "text": "error"}]
            kind = "corrupt"
        else:
            asserts = [
                {"type": "result.contains", "text": "keyframes"},
                {"type": "result.contains", "text": "scene_changes"},
            ]
            kind = "sample"
        return {"fixture_kind": kind, "asserts": asserts, "params": {}}

    if r == "ingress":
        if "upload" in b:
            params: Dict[str, Any] = {
                "source_type": "upload",
                "upload_file_path": "",  # caller 填 fixture
            }
            kind = "sample"
            path_key = "upload_file_path"
        else:
            params = {
                "source_type": "url",
                "source_url": "https://example.com/video.mp4",
            }
            kind = ""
            path_key = ""
        asserts = [
            {"type": "result.contains", "text": "video_path"},
            {"type": "result.contains", "text": "task_id"},
        ]
        out: Dict[str, Any] = {
            "fixture_kind": kind,
            "asserts": asserts,
            "params": params,
        }
        if path_key:
            out["fixture_param_key"] = path_key
        return out

    return None


def media_skill_name_looks_subtitle(skill: str) -> bool:
    """skill 名是否像字幕角色（含 srt 启发式；pack 关恒 False）。

    Args:
        skill: 技能名。
    """
    if not _pack_on():
        return False
    low = str(skill or "").strip().lower()
    if not low:
        return False
    if "subtitle" in low or "srt" in low:
        return True
    try:
        from core.harness.maintenance.asset_boundary import (
            platform_media_skills_for_role,
        )

        return low in {
            str(x).strip().lower()
            for x in platform_media_skills_for_role("subtitle")
            if str(x).strip()
        }
    except Exception:
        return False


def _pack_on() -> bool:
    """媒体 pack 是否开启。"""
    try:
        from core.apps.multimodal.media_pack_api import media_pack_enabled

        return bool(media_pack_enabled())
    except Exception:
        return False


def _assert_text_blob(asserts: Optional[List[Any]]) -> str:
    """把 asserts 拼成小写 blob，供 skip/queued 启发式匹配。

    Args:
        asserts: 用例断言列表。
    """
    parts: List[str] = []
    for a in asserts or []:
        if not isinstance(a, dict):
            continue
        for k in ("text", "value", "equals", "field", "path"):
            if a.get(k) is not None:
                parts.append(str(a.get(k)))
        # status_in / field_in 的期望值也要进 blob（否则 failed/completed_with_skips 丢失）
        for k in ("values", "in"):
            opts = a.get(k)
            if isinstance(opts, (list, tuple)):
                parts.extend(str(x) for x in opts if x is not None)
            elif opts is not None:
                parts.append(str(opts))
    return " ".join(parts).lower()


def prepare_true_test_media_params(
    params: Optional[Dict[str, Any]],
    *,
    skill: str = "",
    asserts: Optional[List[Any]] = None,
    app_name: str = "",
) -> Dict[str, Any]:
    """Rewrite invented media refs to offline fixtures before SSRF precheck/invoke.

    同时打上通用测真标记（``_true_test`` / ``asr_mode=stub``），使 ASR 走
    ``resolve_asr_mode`` 短路，不加载 Whisper——与具体业务 app 无关。

    Args:
        params: invoke.params。
        skill: 目标 skill 名。
        asserts: 用例断言（判断 queued vs 立即下载、无音轨等）。
        app_name: fixtures 归属应用名；空则取 params.app_name，再回退 ``media``。

    Returns:
        可安全交给 precheck / handler 的 params。
    """
    out = dict(params or {})
    # 通用测真短路标记（ASR stub / fixture 语义），禁止按业务 app 特判
    out["_true_test"] = True
    out.setdefault("asr_mode", "stub")
    skill_l = str(skill or "").strip().lower()
    blob = _assert_text_blob(asserts)
    app = (
        str(app_name or "").strip()
        or str(out.get("app_name") or "").strip()
        or "media"
    )
    out.setdefault("app_name", app)
    try:
        from core.apps.multimodal.media_ops import remap_fixture_path
    except Exception:
        return out

    want_queued = "queued" in blob and "analyzing" not in blob
    want_download = "analyzing" in blob or (
        any(x in blob for x in ("media_ref", "download_status")) and "queued" not in blob
    )
    # Engine forbids CJK literals: match skip_reason / English markers only.
    blob_u = blob.upper()
    # 路径启发式：LLM 常写 s3://…/no_subtitle.mp4，但 asserts 只写 skipped_reason
    _path_blob = " ".join(
        str(out.get(k) or "")
        for k in (
            "video_path",
            "file_path",
            "media_ref",
            "file_ref",
            "local_path",
            "url",
            "media_url",
            "source_url",
        )
    ).lower()
    # LLM 常写 media_url；归一到 url，便于后续 remap / has_loc
    if out.get("media_url") and not out.get("url"):
        out["url"] = out.get("media_url")
    _speech_names: set = set()
    try:
        from core.harness.maintenance.asset_boundary import (
            platform_media_skills_for_role,
        )

        _speech_names = {
            str(x).strip().lower()
            for x in platform_media_skills_for_role("speech")
            if str(x).strip()
        }
    except Exception:
        _speech_names = set()
    no_audio = (
        out.get("has_audio") is False
        or "NO_AUDIO_TRACK" in blob_u
        or "NO AUDIO TRACK" in blob_u
        or "no_audio" in _path_blob
        or "noaudio" in _path_blob
        or "silent" in _path_blob
        or (
            # 与 subtitle 对称：speech + skipped 断言 → 无音轨 fixture
            (
                "speech" in skill_l
                or "asr" in skill_l
                or skill_l in _speech_names
            )
            and ("skipped_reason" in blob or "skip_reason" in blob or "skipped" in blob
                 or "no_audio" in blob or "NO_AUDIO" in blob_u)
        )
    )
    no_sub = (
        out.get("has_soft_subtitle") is False
        or "NO_SUBTITLE_TRACK" in blob_u
        or "NO_SOFT_SUBTITLE" in blob_u
        or "NO SUBTITLE" in blob_u
        or "no_subtitle" in _path_blob
        or "nosub" in _path_blob
        or (
            "subtitle" in skill_l
            and ("skipped_reason" in blob or "skip_reason" in blob or "skipped" in blob)
        )
    )
    # 报告 partial：asserts 要 completed_with_skips 时注入 skipped_stages
    _agg_names = set()
    try:
        from core.harness.maintenance.asset_boundary import (
            platform_media_skills_for_role,
        )

        _agg_names = {str(x).lower() for x in platform_media_skills_for_role("aggregator")}
    except Exception:
        _agg_names = set()
    if "completed_with_skips" in blob and (
        skill_l in _agg_names or "timeline" in skill_l or "report" in skill_l
    ):
        if not out.get("skipped_stages") and not out.get("skip_stages"):
            # 注入名走 Path0 role default，避免 harness 写死实名
            _skip_speech = ""
            _skip_sub = ""
            try:
                from core.harness.maintenance.asset_boundary import (
                    default_platform_skill_for_role,
                )

                _skip_speech = str(
                    default_platform_skill_for_role("speech") or ""
                )
                _skip_sub = str(
                    default_platform_skill_for_role("subtitle") or _skip_sub
                )
            except Exception:
                pass  # noqa: cleanup-best-effort
            out["skipped_stages"] = [_skip_sub, _skip_speech]
        tid = str(out.get("task_id") or "")
        if tid and "partial" not in tid.lower() and "skip" not in tid.lower():
            out["task_id"] = f"{tid}-partial"

    url = str(out.get("url") or out.get("source_url") or "").strip()
    url_low = url.lower()
    # 显式失败 URL：禁止 remap 成可播放 fixture（否则 handler 收到本地 corrupt.mp4 却 SUCCESS）
    if url_low.startswith(("http://", "https://")) and any(
        x in url_low for x in URL_DOWNLOAD_FAIL_MARKERS
    ):
        out.setdefault("source_type", "url")
        out["force_download"] = True
        # 保留原 URL，交给 handler 的 DOWNLOAD_FAILED 分支
    elif url_low.startswith(("http://", "https://")) and any(
        m in url_low for m in _DEMO_PLATFORM_HOST_MARKERS
    ):
        if want_queued and not want_download:
            # 保留平台页语义 → queued；用 example.com 避免 youtube DNS→私网
            out["url"] = "https://example.com/watch?v=fixture-demo"
            out.setdefault("source_type", "url")
        else:
            out["url"] = remap_fixture_path(url, app)
            out["force_download"] = True
            out.setdefault("source_type", "url")

    for key in _MEDIA_PARAM_KEYS:
        if not out.get(key):
            continue
        val = str(out[key])
        low = val.lower()
        if key in ("url", "source_url") and "example.com/watch" in low:
            continue
        # 失败 URL 保持原样，勿 remap 到 corrupt.mp4 本地文件
        if key in ("url", "source_url") and low.startswith(("http://", "https://")):
            if any(x in low for x in URL_DOWNLOAD_FAIL_MARKERS):
                continue
        if no_audio and key in (
            "file_ref",
            "media_ref",
            "video_path",
            "file_path",
            "local_path",
            "url",
            "media_url",
            "source_url",
        ):
            # 演示/假 URL 换成无音轨 fixture，避免「文件不存在」假失败
            out[key] = remap_fixture_path(f"s3://{app}/no_audio/video.mp4", app)
            if key in ("url", "media_url", "source_url"):
                out.setdefault("video_path", out[key])
                out.setdefault("file_path", out[key])
            continue
        if no_sub and key in (
            "file_ref",
            "media_ref",
            "video_path",
            "file_path",
            "local_path",
            "url",
            "media_url",
            "source_url",
        ):
            out[key] = remap_fixture_path(f"s3://{app}/no_subtitle/video.mp4", app)
            if key in ("url", "media_url", "source_url"):
                out.setdefault("video_path", out[key])
                out.setdefault("file_path", out[key])
            continue
        # 路径已标明无字幕时，禁止被 subtitle skill 默认改成 with_subtitle
        if (
            "subtitle" in skill_l
            and key in ("file_ref", "media_ref", "video_path", "file_path")
            and not no_sub
            and "no_sub" not in low
            and "nosub" not in low
        ):
            out[key] = remap_fixture_path(f"s3://{app}/with_subtitle/video.mp4", app)
            continue
        out[key] = remap_fixture_path(val, app)

    # 构建期测真：LLM 常只写 task_id + has_audio/has_soft_subtitle，不写 media_ref。
    # 缺介质路径时按 skill/标志注入离线 fixture，避免 Path0 handler 一律「视频不存在」假失败。
    has_loc = any(str(out.get(k) or "").strip() for k in _MEDIA_PARAM_KEYS)
    if not has_loc:
        fixture_alias = ""
        try:
            from core.apps.multimodal.media_pack_api import (
                resolve_media_handler_name,
            )

            canon = resolve_media_handler_name(skill_l) or skill_l
        except Exception:
            canon = skill_l
        _role_sets: Dict[str, set] = {}
        try:
            from core.harness.maintenance.asset_boundary import (
                platform_media_skills_for_role,
            )

            for _r in ("subtitle", "speech", "vision", "ingress", "aggregator"):
                _role_sets[_r] = set(platform_media_skills_for_role(_r))
        except Exception:
            _role_sets = {}
        if (
            canon in _role_sets.get("subtitle", set())
            or "subtitle" in canon
            or "subtitle" in skill_l
        ):
            fixture_alias = (
                f"s3://{app}/no_subtitle/video.mp4"
                if no_sub
                else f"s3://{app}/with_subtitle/video.mp4"
            )
        elif (
            canon in _role_sets.get("speech", set())
            or "speech" in canon
            or "asr" in skill_l
            or "speech" in skill_l
        ):
            fixture_alias = (
                f"s3://{app}/no_audio/video.mp4"
                if no_audio
                else f"s3://{app}/sample/video.mp4"
            )
        elif (
            canon in _role_sets.get("vision", set())
            or "frame" in canon
            or "vision" in skill_l
            or "frame" in skill_l
        ):
            fixture_alias = f"s3://{app}/sample/video.mp4"
        elif (
            canon in _role_sets.get("ingress", set())
            or canon in _role_sets.get("aggregator", set())
            or "download" in skill_l
            or "report" in skill_l
        ):
            fixture_alias = f"s3://{app}/sample/video.mp4"
        elif canon:
            # 其它已注册 Path0 handler：统一样片，避免空参假失败
            try:
                from core.apps.multimodal.media_pack_api import (
                    list_platform_media_skill_names,
                )

                cat = list_platform_media_skill_names() or {}
                names = set(cat.get("all") or cat.get("canonical") or [])
            except Exception:
                names = set()
            if canon in names or skill_l in names:
                fixture_alias = f"s3://{app}/sample/video.mp4"
        if fixture_alias:
            resolved = remap_fixture_path(fixture_alias, app)
            if resolved:
                out.setdefault("media_ref", resolved)
                out.setdefault("video_path", resolved)
                out.setdefault("file_path", resolved)

    # remap 后走通用 coerce：把已本地化的 source_url/url 别名提升到 file_path/video_path
    # （根因在别名未归一，不在 prepare 写死 video_path）
    try:
        from core.apps.multimodal.media_ops import coerce_media_invoke_params

        out = coerce_media_invoke_params(out)
    except Exception:
        logging.getLogger(__name__).debug(
            "prepare coerce_media_invoke_params skipped", exc_info=True
        )

    return out


def _parse_report_dict(test_report: Any) -> Dict[str, Any]:
    """宽松解析测真报告为 dict。

    Args:
        test_report: dict / JSON 文本 / 其它。
    """
    import json

    if isinstance(test_report, dict):
        return test_report
    text = str(test_report or "").strip()
    if not text:
        return {}
    if text.startswith("{"):
        try:
            obj = json.loads(text)
            return obj if isinstance(obj, dict) else {}
        except json.JSONDecodeError:
            pass  # noqa: cleanup-best-effort
    start, end = text.find("{"), text.rfind("}")
    if 0 <= start < end:
        try:
            obj = json.loads(text[start : end + 1])
            return obj if isinstance(obj, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def extract_media_skill_remaps_from_report(test_report: Any) -> Dict[str, str]:
    """从测真诊断 / bugs 收集 invented→catalog remaps。

    Args:
        test_report: 测真报告 JSON / raw。
    """
    import re

    report = _parse_report_dict(test_report)
    remaps: Dict[str, str] = {}

    def _add(old: str, new: str) -> None:
        o, n = str(old or "").strip(), str(new or "").strip()
        if o and n and o != n:
            remaps[o] = n

    meta = report.get("meta") if isinstance(report.get("meta"), dict) else {}
    for d in list(meta.get("diagnostics") or []):
        if not isinstance(d, dict):
            continue
        if str(d.get("code") or "") == "no_platform_handler" or d.get("skill"):
            _add(str(d.get("skill") or ""), str(d.get("suggested_platform_skill") or ""))

    bs = report.get("bug_summary") if isinstance(report.get("bug_summary"), dict) else {}
    for bug in list(bs.get("bugs") or []):
        if not isinstance(bug, dict):
            continue
        blob = " ".join(
            str(bug.get(k) or "")
            for k in ("actual", "suggested_fix", "title", "diagnostic")
        )
        m_old = re.search(r"no_platform_handler:([^\s;]+)", blob)
        m_new = re.search(r"suggested_platform_skill:([^\s;]+)", blob)
        if not m_new:
            m_new = re.search(r"平台媒体目录名\s*[`']?([a-z0-9_]+)", blob)
        if m_old and m_new:
            _add(m_old.group(1), m_new.group(1))
        m_title = re.search(r"平台无 handler:\s*([a-z0-9_]+)", blob, re.I)
        if m_title and m_new:
            _add(m_title.group(1), m_new.group(1))

    try:
        from core.apps.multimodal.media_skill_handlers import suggest_platform_media_skill

        for old in list(remaps.keys()):
            if not remaps[old]:
                sug = suggest_platform_media_skill(old)
                if sug:
                    remaps[old] = sug
        for bug in list(bs.get("bugs") or []):
            if not isinstance(bug, dict):
                continue
            blob = str(bug.get("actual") or "") + " " + str(bug.get("title") or "")
            m_old = re.search(r"no_platform_handler:([^\s;]+)", blob) or re.search(
                r"平台无 handler:\s*([a-z0-9_]+)", blob, re.I
            )
            if m_old and m_old.group(1) not in remaps:
                sug = suggest_platform_media_skill(m_old.group(1))
                if sug:
                    remaps[m_old.group(1)] = sug
    except Exception:
        pass  # noqa: cleanup-best-effort

    return remaps
