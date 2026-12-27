"""媒体 pack 窄接口（供 harness 调用，避免宽 import ``media_skill_handlers``）。

职责：转发 catalog / resolve / 执行入口、PRD 垂直推断与测真 fixture prepare。
非目标：不复制 handler 业务逻辑；合同校验见 ``media_pack_contracts``。

入口：``resolve_media_handler_name`` / ``list_platform_media_skill_names`` /
``execute_media_skill`` / ``infer_speech_pipeline`` /
``prepare_true_test_media_params`` 等；harness 应只从此模块 import。
"""

from __future__ import annotations

import os

from core.apps.multimodal.media_pack_prd import (  # noqa: F401 — re-export
    apply_media_prd_infer,
    default_transcript_section,
    infer_speech_pipeline,
    infer_url_scope,
    is_asr_required_pipeline,
    is_features_only_pipeline,
    media_open_decision_keys,
    media_prd_infer_kinds,
    parse_prd_obj,
    resolve_speech_pipeline_from_obj,
    scrub_out_of_scope_pack_triggers,
    speech_pipeline_fe_guidance,
)
from core.apps.multimodal.media_pack_true_test import (  # noqa: F401 — re-export
    URL_DOWNLOAD_FAIL_MARKERS,
    demo_platform_host_markers,
    extract_media_skill_remaps_from_report,
    media_assert_needle_aliases,
    media_contains_synonyms,
    media_field_gte_paths,
    media_field_path_aliases,
    media_fixture_alias,
    media_handler_fix_signals,
    media_overview_token_covered,
    media_section_key_type_hints,
    media_acoustic_labels_key,
    media_acoustic_nested_fields,
    media_allowed_video_extensions,
    media_default_dashboard_sections,
    media_default_keyframes_contains_assert,
    media_enrich_role_case,
    media_fix_plan_frontend_needles,
    media_input_only_needles,
    media_max_upload_bytes,
    media_qa_commitment_needles,
    media_result_section_type_aliases,
    media_result_section_types,
    media_skill_body_hints,
    media_skill_name_looks_subtitle,
    media_skip_assert_needles,
    media_speech_merge_acoustic_clause,
    media_speech_merge_desc_markers,
    media_status_value_aliases,
    media_vision_interval_input_needles,
    media_vision_output_needles,
    media_vision_weak_needles,
    prepare_true_test_media_params,
)
from core.apps.multimodal.media_skill_handlers import (  # noqa: F401 — re-export
    HANDLERS,
    execute_media_skill,
    is_prompt_only_skill_name,
    list_platform_media_skill_names,
    path0_qa_for_invent_name,
    prune_invent_alias_skill_dirs,
    resolve_media_handler_name,
    resolve_platform_media_skill,
    suggest_platform_media_skill,
)

# 垂直 PRD gate / sanitize 种子的 domain_id（关 pack 时跳过加载与物化）
_MEDIA_PACK_DOMAIN_IDS = frozenset({"media"})


def media_pack_enabled() -> bool:
    """媒体垂直 pack 是否启用（默认开）。

    Returns:
        ``AIPLAT_MEDIA_PACK`` 为 0/false/off/no 时 False；未设或其它值 True。
    """
    raw = (os.environ.get("AIPLAT_MEDIA_PACK") or "1").strip().lower()
    return raw not in ("0", "false", "off", "no", "")


def media_pack_domain_ids() -> frozenset:
    """媒体 pack 拥有的 PRD gate ``domain_id`` 集合。"""
    return _MEDIA_PACK_DOMAIN_IDS


__all__ = [
    "HANDLERS",
    "URL_DOWNLOAD_FAIL_MARKERS",
    "apply_media_prd_infer",
    "default_transcript_section",
    "execute_media_skill",
    "extract_media_skill_remaps_from_report",
    "infer_speech_pipeline",
    "infer_url_scope",
    "is_asr_required_pipeline",
    "is_features_only_pipeline",
    "is_prompt_only_skill_name",
    "list_platform_media_skill_names",
    "media_open_decision_keys",
    "demo_platform_host_markers",
    "media_assert_needle_aliases",
    "media_contains_synonyms",
    "media_field_gte_paths",
    "media_field_path_aliases",
    "media_fixture_alias",
    "media_handler_fix_signals",
    "media_overview_token_covered",
    "media_pack_domain_ids",
    "media_pack_enabled",
    "media_section_key_type_hints",
    "media_acoustic_labels_key",
    "media_acoustic_nested_fields",
    "media_allowed_video_extensions",
    "media_default_dashboard_sections",
    "media_default_keyframes_contains_assert",
    "media_enrich_role_case",
    "media_fix_plan_frontend_needles",
    "media_input_only_needles",
    "media_max_upload_bytes",
    "media_qa_commitment_needles",
    "media_result_section_type_aliases",
    "media_result_section_types",
    "media_skill_body_hints",
    "media_skill_name_looks_subtitle",
    "media_skip_assert_needles",
    "media_speech_merge_acoustic_clause",
    "media_speech_merge_desc_markers",
    "media_status_value_aliases",
    "media_vision_interval_input_needles",
    "media_vision_output_needles",
    "media_vision_weak_needles",
    "media_prd_infer_kinds",
    "parse_prd_obj",
    "path0_qa_for_invent_name",
    "prepare_true_test_media_params",
    "prune_invent_alias_skill_dirs",
    "resolve_media_handler_name",
    "resolve_platform_media_skill",
    "resolve_speech_pipeline_from_obj",
    "scrub_out_of_scope_pack_triggers",
    "speech_pipeline_fe_guidance",
    "suggest_platform_media_skill",
]
