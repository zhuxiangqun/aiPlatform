"""test_executor：跑前按题意改写 invoke.skill。"""
from __future__ import annotations

from core.engine.skills.test_executor.handler import _realign_true_test_invoke_roles
from core.harness.maintenance.asset_boundary import load_asset_boundary_rules


def test_handler_realigns_analysis_bound_cases_before_run():
    """params.analysis 绑错到 ingress 时，handler 入口应改到 Path0 role。"""
    load_asset_boundary_rules.cache_clear()
    cases = [
        {
            "id": "TQ-010",
            "execution": "skill_invoke",
            "target_skill": "video_downloader",
            "invoke": {
                "skill": "video_downloader",
                "params": {"analysis": ["subtitles"]},
            },
            "asserts": [
                {"type": "result.contains", "field": "subtitles", "value": "track_type"}
            ],
        },
        {
            "id": "TQ-014",
            "execution": "skill_invoke",
            "target_skill": "video_downloader",
            "invoke": {
                "skill": "video_downloader",
                "params": {"analysis": ["speech_analysis"]},
            },
            "asserts": [
                {
                    "type": "result.contains",
                    "field": "acoustic_labels",
                    "value": "language",
                }
            ],
        },
    ]
    out = _realign_true_test_invoke_roles(cases)
    by = {q["id"]: q for q in out}
    assert (by["TQ-010"].get("invoke") or {}).get("skill") == "subtitle_extractor"
    assert by["TQ-010"].get("target_skill") == "subtitle_extractor"
    assert (by["TQ-014"].get("invoke") or {}).get("skill") == "speech_analyzer"


def test_handler_realigns_frame_analysis_and_combo_before_run():
    """frame_analysis 错绑 ingress；四类分析应改到 aggregator，禁止落在单一 speech。"""
    load_asset_boundary_rules.cache_clear()
    cases = [
        {
            "id": "TQ-006",
            "execution": "skill_invoke",
            "target_skill": "video_downloader",
            "invoke": {
                "skill": "video_downloader",
                "params": {"analysis": ["frame_analysis"]},
            },
            "asserts": [
                {
                    "type": "result.contains",
                    "field": "frame_analysis",
                    "value": "frame_analysis",
                }
            ],
        },
        {
            "id": "TQ-013",
            "execution": "skill_invoke",
            "target_skill": "speech_analyzer",
            "invoke": {
                "skill": "speech_analyzer",
                "params": {
                    "analysis": [
                        "speech_transcription",
                        "frame_analysis",
                        "subtitle_extraction",
                        "speech_analysis",
                    ]
                },
            },
            "asserts": [
                {"type": "result.contains", "field": "transcript"},
                {"type": "result.contains", "field": "frame_analysis"},
                {"type": "result.contains", "text": "keyframes"},
            ],
        },
    ]
    out = _realign_true_test_invoke_roles(cases)
    by = {q["id"]: q for q in out}
    assert (by["TQ-006"].get("invoke") or {}).get("skill") == "frame_analyzer"
    assert (by["TQ-013"].get("invoke") or {}).get("skill") == "report_json_export"
