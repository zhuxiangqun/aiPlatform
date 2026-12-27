"""媒体 pack PRD 决策推断（Path0 垂直语义，非 harness）。

职责：从 PRD 正文推断 ``speech_pipeline`` / ``url_source_scope`` 等 media 决策枚举。
非目标：不改 PRD 结构、不跑质量门；通用 normalize/upsert 仍在 ``prd_quality_gate``。

入口：``infer_speech_pipeline`` / ``infer_url_scope`` / ``resolve_speech_pipeline_from_obj``。
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, Optional, Tuple

_NO_ASR_RE = re.compile(
    r"不(?:做|进行|支持|生成|执行|包含|含)?\s*(?:语音到文字的?|语音|逐字)?转写|"
    r"不转写|无转写|非转写|不做\s*ASR|不生成逐字|不进行语音到文字"
)
_ASR_POS_RE = re.compile(r"\bASR\b|Whisper|语音转写|逐字转写")
_FEATURES_RE = re.compile(r"语种|说话人|情绪|语速|静音")
_URL_DIRECT_RE = re.compile(
    r"直链|http/?/?https|媒体文件\s*URL|直接下载|粘贴\s*URL|URL\s*(?:导入|粘贴)"
)
_URL_PLAT_RE = re.compile(r"YouTube|Bilibili|B站|Vimeo|平台(?:页|链接)|解析(?:链接|页面)")

_ASR_PIPELINES = frozenset({"asr", "hybrid"})
_FEATURES_ONLY_PIPELINES = frozenset({"audio_features_only", "features_only", "none"})

# 结果页 transcript 区块默认文案（产品中文留在 pack，勿写回 harness）
_TRANSCRIPT_SECTION_LABEL = "语音转写"

# 否定/不做条款里易误触发 media pack 的词（含产品中文）
_PACK_TRIGGER_SCRUB = re.compile(
    r"转写|ASR|字幕|音轨|VLM|说话人|画面分析|时间线报告|字幕轨道|"
    r"MP4|MKV|AVI|MOV|\bvideo\b|视频",
    re.IGNORECASE,
)

# gate 追踪 open decisions 时的 media 决策键
_MEDIA_OPEN_DECISION_KEYS = (
    "speech_pipeline",
    "subtitle_scope",
    "vision_tag_granularity",
    "url_source_scope",
)


def default_transcript_section() -> Dict[str, str]:
    """ASR 结果页默认 section（key/label/type）。

    Returns:
        可直接插入 ``result_dashboard.sections`` 的 dict。
    """
    return {
        "key": "transcript",
        "label": _TRANSCRIPT_SECTION_LABEL,
        "type": "subtitle_timeline",
    }


def scrub_out_of_scope_pack_triggers(clause: str) -> str:
    """抹掉否定条款中的 pack 触发词（替换为 ``·``）。

    Args:
        clause: 「明确不做」等短句片段。
    """
    return _PACK_TRIGGER_SCRUB.sub("·", str(clause or ""))


def media_open_decision_keys() -> Tuple[str, ...]:
    """media pack 相关 decisions 键（供 gate 追踪未决项）。"""
    return _MEDIA_OPEN_DECISION_KEYS


def infer_speech_pipeline(blob: str) -> Optional[Tuple[str, str]]:
    """从 PRD 全文推断 ``speech_pipeline``。

    Args:
        blob: PRD 序列化正文（可含中文产品叙述）。

    Returns:
        ``(value, note_suffix)``；无法推断时 None。
        note_suffix 供 gate 拼 ``auto:{pack}:infer_speech_pipeline={suffix}``。
    """
    text = blob or ""
    if _NO_ASR_RE.search(text):
        return ("audio_features_only", "audio_features_only")
    stripped = _NO_ASR_RE.sub("", text)
    if _ASR_POS_RE.search(stripped):
        return ("asr", "asr")
    if _FEATURES_RE.search(text):
        return ("audio_features_only", "audio_features_only(inferred)")
    return None


def infer_url_scope(blob: str) -> str:
    """从 PRD 全文推断 ``url_source_scope``。

    Args:
        blob: PRD 序列化正文。

    Returns:
        ``both`` / ``platform_page`` / ``direct_media_url``。
    """
    text = blob or ""
    has_direct = bool(_URL_DIRECT_RE.search(text))
    has_plat = bool(_URL_PLAT_RE.search(text))
    if has_direct and has_plat:
        return "both"
    if has_plat:
        return "platform_page"
    return "direct_media_url"


def resolve_speech_pipeline_from_obj(obj: Any) -> str:
    """从 PRD / artifact dict 提取或启发式推断 speech_pipeline。

    Args:
        obj: 已解析的 PRD dict（含 ``decisions``）或任意 JSON 可序列化对象。

    Returns:
        小写枚举值；无法判定时空串。
    """
    if not isinstance(obj, dict):
        return ""
    decisions = obj.get("decisions") if isinstance(obj.get("decisions"), dict) else {}
    sp = str(decisions.get("speech_pipeline") or "").strip().lower()
    if sp:
        return sp
    blob = json.dumps(obj, ensure_ascii=False).lower()
    if any(k in blob for k in ("asr", "speech_to_text", "transcript", "speech_pipeline")):
        if "no_asr" not in blob and "audio_features_only" not in blob:
            return "asr"
    if "audio_features_only" in blob or "no_transcript" in blob:
        return "audio_features_only"
    return ""


def is_asr_required_pipeline(speech_pipeline: str) -> bool:
    """是否要求结果页含 transcript 区块。

    Args:
        speech_pipeline: decisions.speech_pipeline 枚举。
    """
    return str(speech_pipeline or "").strip().lower() in _ASR_PIPELINES


def is_features_only_pipeline(speech_pipeline: str) -> bool:
    """是否禁止转写 / ASR 结果区块。

    Args:
        speech_pipeline: decisions.speech_pipeline 枚举。
    """
    return str(speech_pipeline or "").strip().lower() in _FEATURES_ONLY_PIPELINES


def speech_pipeline_fe_guidance(speech_pipeline: str) -> str:
    """工厂 FE 上下文：按 speech_pipeline 追加强制区块说明（含产品中文）。

    Args:
        speech_pipeline: 已解析的枚举值。

    Returns:
        多行说明；未知枚举时空串。
    """
    sp = str(speech_pipeline or "").strip().lower()
    if not sp:
        return ""
    lines = [
        "## speech_pipeline（工厂强制 — 来自 PRD decisions，决定结果页转写区块）",
        f"value: {sp}",
    ]
    if is_asr_required_pipeline(sp):
        sec = default_transcript_section()
        lines.append(
            "要求：result_dashboard.sections **必须**含 "
            f'{sec}；'
            "禁止仅用 subtitle/summary 冒充转写。"
        )
    elif is_features_only_pipeline(sp):
        lines.append(
            "要求：sections **禁止**「语音识别/转写/ASR」文案与 transcript section；"
            "用「语音声学特征 / VAD」。"
        )
    return "\n".join(lines)


def media_prd_infer_kinds() -> frozenset:
    """PRD gate 中由本 pack 承接的 infer_* action kind 集合。"""
    return frozenset({"infer_speech_pipeline", "infer_url_scope"})


def apply_media_prd_infer(
    kind: str,
    *,
    blob: str,
    decisions: Dict[str, Any],
) -> Optional[str]:
    """执行 media pack 的 infer_*；已有决策则跳过。

    Args:
        kind: action kind（``infer_speech_pipeline`` / ``infer_url_scope``）。
        blob: PRD 全文。
        decisions: 可变 decisions dict（就地写入）。

    Returns:
        写入成功时的 note 后缀（供 ``auto:{pack}:{kind}={suffix}``）；跳过/未知时 None。
    """
    k = str(kind or "").strip()
    if k == "infer_url_scope":
        if decisions.get("url_source_scope"):
            return None
        decisions["url_source_scope"] = infer_url_scope(blob)
        return str(decisions["url_source_scope"])
    if k == "infer_speech_pipeline":
        if decisions.get("speech_pipeline"):
            return None
        hit = infer_speech_pipeline(blob)
        if not hit:
            return None
        decisions["speech_pipeline"] = hit[0]
        return hit[1]
    return None


def parse_prd_obj(src: Any) -> Dict[str, Any]:
    """尽力把 PRD 源解析为 dict（raw_output / JSON 字符串）。

    Args:
        src: PRD 源（dict / JSON 字符串 / 含 raw_output）。

    Returns:
        解析后的 dict；失败时空 dict。
    """
    obj: Any = src
    if isinstance(src, dict):
        raw = src.get("raw_output")
        if isinstance(raw, str) and raw.strip().startswith("{"):
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError:
                obj = src
        elif isinstance(raw, dict):
            obj = raw
    if isinstance(obj, str) and obj.strip().startswith("{"):
        try:
            obj = json.loads(obj)
        except json.JSONDecodeError:
            return {}
    return obj if isinstance(obj, dict) else {}
